"""Exercise the packaged executable with local RPH recordings.

With --recording, verify the supplied file without modifying it. The optional
legacy comparison check uses one original recording and five in-memory variants.
"""
import argparse
from base64 import b64decode
import hmac
import json
from pathlib import Path
import re
import secrets
import socket
import struct
import subprocess
import sys
import tempfile
import math
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener, urlopen
import numpy as np
from rph_reader import read_rph

class UploadRejected(ValueError):
    pass


def upload_recording(url, name, data):
    """Exercise the authenticated transport against an engine started by the verifier."""
    from wsproto import ConnectionType, WSConnection, events as ws

    opener = build_opener(ProxyHandler({}))
    with opener.open(url, timeout=20) as response:
        html = response.read()
    key = b64decode(re.search(rb'name="upload-session" content="([A-Za-z0-9+/=]+)"', html)[1])
    local = urlsplit(url)
    protocol = "eaf-upload." + secrets.token_hex(32)
    peer = WSConnection(ConnectionType.CLIENT)
    with socket.create_connection((local.hostname, local.port), timeout=20) as connection:
        def send(event):
            connection.sendall(peer.send(event))

        def text_message():
            chunks = []
            while block := connection.recv(64 * 1024):
                peer.receive_data(block)
                for event in peer.events():
                    if isinstance(event, ws.TextMessage):
                        chunks.append(event.data)
                        if event.message_finished:
                            return "".join(chunks)
                    elif isinstance(event, ws.CloseConnection):
                        raise RuntimeError("The local recording connection closed.")
            raise RuntimeError("The local recording connection closed.")

        send(ws.Request(host=local.netloc, target=local.path + "upload", subprotocols=[protocol]))
        expected = hmac.digest(key, protocol.encode("ascii"), "sha256").hex()
        if not hmac.compare_digest(text_message(), expected):
            raise RuntimeError("The local recording connection could not be verified.")
        send(ws.TextMessage(data=name))
        send(ws.BytesMessage(data=data))
        result = json.loads(text_message())
        if "error" in result:
            raise UploadRejected(result["error"])
        return result


def call(url, route, body=None):
    req=Request(url+route,data=json.dumps(body).encode() if body is not None else None)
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
            info = upload_recording(url, path.name, raw)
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
                upload_recording(url, "truncated.rph", raw[:-1])
            except UploadRejected:
                pass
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
            real = upload_recording(url, "legacy-fixture.rph", raw)
            # Change just the first recorded value to distinguish comparison inputs.
            offset=23
            for _ in range(struct.unpack_from('<H',raw,21)[0]):offset+=1+raw[offset]
            offset+=6
            values = [value for value in range(6) if value != recording.values[0, 0]][:5]
            for index, value in enumerate(values, start=1):
                changed = bytearray(raw)
                struct.pack_into("<f", changed, offset, value)
                upload_recording(url, f"comparison-{index}.rph", bytes(changed))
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
            try:upload_recording(url,'broken.rph',raw[:-10]);raise AssertionError('Truncated file accepted')
            except UploadRejected:pass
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
