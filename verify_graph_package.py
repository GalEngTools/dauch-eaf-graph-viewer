"""Exercise the packaged executable with local RPH recordings.

With --recording, verify the supplied file without modifying it. The optional
legacy comparison check uses one original recording and five in-memory variants.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import math
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import numpy as np
from rph_reader import read_rph

def call(url, route, body=None, raw=False):
    req=Request(url+route,data=body if raw else json.dumps(body).encode() if body is not None else None)
    with urlopen(req,timeout=60) as r:return json.load(r)


def launch(directory, executable=None):
    executable = Path(executable or sys.argv[1]).resolve()
    p=subprocess.Popen([str(executable),'--no-browser','--views',directory],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    url=p.stdout.readline().strip()
    if not url.startswith('http://127.0.0.1:'):
        p.terminate();raise AssertionError('Packaged viewer failed to start: '+p.stderr.read())
    return p,url


def verify_recording(executable, path):
    raw = path.read_bytes()
    recording = read_rph(raw)
    gaps = np.flatnonzero(recording.gap_after) + 1
    with tempfile.TemporaryDirectory() as directory:
        process, url = launch(directory, executable)
        try:
            route = "upload?" + urlencode({"name": path.name})
            info = call(url, route, raw, True)
            assert info["rph_layout"] == recording.layout
            assert info["signals"] == recording.names and info["rows"] == len(recording.milliseconds)
            assert info["gaps"] == recording.gaps
            query = {"files": [info["id"]], "chart": "scatter"}

            def expected_column(index):
                padded = np.insert(recording.values[:, index].astype(float), gaps, np.nan)
                return [value if math.isfinite(value) else None for value in padded]

            times = np.insert(recording.milliseconds.astype(float), gaps, np.nan)
            clock = call(url, "plot", {**query, "x": "clock", "signals": [{"name": recording.names[0]}]})
            assert not clock["missing"] and len(clock["traces"]) == 1
            assert clock["traces"][0]["x"] == [value if math.isfinite(value) else None for value in times]

            for offset in range(0, len(recording.names), 16):
                names = recording.names[offset:offset + 16]
                result = call(url, "plot", {**query, "signals": [{"name": name} for name in names]})
                assert not result["missing"] and len(result["traces"]) == len(names)
                for index, trace in enumerate(result["traces"], offset):
                    assert trace["y"] == expected_column(index), f"Y values differ in column {index + 1}"

            for index, name in enumerate(recording.names):
                result = call(url, "plot", {**query, "x": "signal", "x_signal": name,
                                           "signals": [{"name": name}]})
                assert not result["missing"] and len(result["traces"]) == 1
                assert result["traces"][0]["x"] == expected_column(index), f"X values differ in column {index + 1}"

            try:
                call(url, "upload?name=truncated.rph", raw[:-1], True)
            except HTTPError as error:
                assert error.code == 400
            else:
                raise AssertionError("Truncated file accepted")
            assert len(call(url, "state")["files"]) == 1
        finally:
            process.terminate()
            process.wait(timeout=10)
    print(f"PASS: {recording.layout} header, {len(recording.names)} signals on X and Y, UTC timestamps, and truncated-file rejection.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recording", type=Path, action="append",
                        help="Verify a supplied legacy or VisualKB RPH. Repeat for multiple files.")
    mode.add_argument("--legacy-fixture", type=Path,
                      help="Verify a legacy RPH with starter-view signals and five comparison variants.")
    args = parser.parse_args()
    if args.recording:
        for path in args.recording:
            verify_recording(args.executable, path)
        return
    raw = args.legacy_fixture.read_bytes()
    recording = read_rph(raw)
    if recording.layout != "legacy":
        parser.error("--legacy-fixture requires a recording with the legacy header")
    rows, columns = recording.values.shape
    plotted_rows = rows + recording.gaps
    with tempfile.TemporaryDirectory() as d:
        p,url=launch(d, args.executable)
        try:
            real = call(url, "upload?name=legacy-fixture.rph", raw, True)
            # Change just the first recorded value to distinguish comparison inputs.
            offset=23
            for _ in range(struct.unpack_from('<H',raw,21)[0]):offset+=1+raw[offset]
            offset+=6
            values = [value for value in range(6) if value != recording.values[0, 0]][:5]
            for index, value in enumerate(values, start=1):
                changed = bytearray(raw)
                struct.pack_into("<f", changed, offset, value)
                call(url, f"upload?name=comparison-{index}.rph", bytes(changed), True)
            state=call(url,'state');assert len(state['files'])==6
            assert all(f['rows'] == rows and len(f['signals']) == columns for f in state['files'])
            for preset in state['presets']:
                for f in state['files']:
                    plotted=call(url,'plot',{**preset,'files':[f['id']]})
                    assert not plotted['missing'];assert len(plotted['traces'])==len(preset['signals'])
                    assert all(t['line']['width']==1 for t in plotted['traces'])
                stacked=call(url,'plot',{**preset,'files':[f['id'] for f in state['files']]})
                assert len(stacked['traces'])==6*len(preset['signals'])
                assert all(len(t['x']) == plotted_rows for t in stacked['traces'])
            # Fetch every signal, individually, to check the complete column map.
            for name in real['signals']:
                plotted=call(url,'plot',{'files':[real['id']],'signals':[{'name':name}]})
                assert len(plotted['traces'])==1 and not plotted['missing']
            # Every real tag must also work as X; it must contain raw signal values,
            # not elapsed time or values drawn from another file.
            for column,name in enumerate(real['signals']):
                xy=call(url,'plot',{'files':[real['id']],'x':'signal','x_signal':name,'chart':'scatter','signals':[{'name':'Current1','axis':'right'}]})
                trace=xy['traces'][0];expected=float(recording.values[0,column])
                assert trace['x'][0]==(expected if math.isfinite(expected) else None)
                assert len(trace['x'])==len(trace['y'])==len(trace['customdata']) == plotted_rows
                assert trace['yaxis']=='y2' and trace['mode']=='markers'
            for chart in ('lines','scatter','both'):
                xy=call(url,'plot',{'files':[f['id'] for f in state['files']],'x':'signal','x_signal':'MWTot','chart':chart,'signals':[{'name':'Current1'}]})
                assert len(xy['traces'])==6 and not xy['missing']
                assert all(not t['connectgaps'] for t in xy['traces'])
            saved={**state['presets'][3],'name':'Package test — saved view','mode':'overlay','width':0.5,'chart':'scatter'}
            for chart,mode in [('lines','lines'),('scatter','markers'),('both','lines+markers')]:
                plotted=call(url,'plot',{**saved,'chart':chart,'files':[f['id'] for f in state['files']]})
                assert all(t['mode']==mode for t in plotted['traces'])
                assert plotted['traces'][0]['marker']['symbol']!=plotted['traces'][len(saved['signals'])]['marker']['symbol']
            for width in (0.5,0.75,1,1.5,2,3):
                plotted=call(url,'plot',{**saved,'width':width,'files':[f['id'] for f in state['files']]})
                assert all(t['line']['width']==width for t in plotted['traces'])
            call(url,'save',saved)
            xy_saved={**saved,'name':'Saved X-Y','x':'signal','x_signal':'MWTot','signals':[{'name':'Current1'}]}
            call(url,'save',xy_saved)
            try:call(url,'upload?name=broken.rph',raw[:-10],True);raise AssertionError('Truncated file accepted')
            except HTTPError as e:assert e.code==400
            with urlopen(url+'plotly.js') as r:assert len(r.read())>1000000
            with urlopen(url) as r:assert b'Previous' in r.read()
            with urlopen(url+'cursor_tools.js') as r:assert b'PinStore' in r.read()
        finally:p.terminate();p.wait(timeout=10)
        p,url=launch(d, args.executable)
        try:
            state=call(url,'state');assert state['views'][0]['name']==saved['name'];assert state['views'][0]['mode']=='overlay'
            assert state['views'][0]['width']==0.5
            assert state['views'][0]['chart']=='scatter'
            xy_view=next(v for v in state['views'] if v['name']=='Saved X-Y')
            assert xy_view['x']=='signal' and xy_view['x_signal']=='MWTot'
        finally:p.terminate();p.wait(timeout=10)
    print('PASS: packaged engine; legacy RPH and five comparison variants; individual and overlaid presets; all signals on Y and X; six-file X-Y in all styles; time and X-Y saved-view restart; malformed-file rejection; bundled offline assets.')


if __name__=='__main__':main()
