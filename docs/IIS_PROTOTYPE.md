# EAF viewer IIS prototype

This test deployment serves the existing viewer at */eaf/* and runs the Python engine behind IIS. It uses anonymous access on a dedicated test site. Follow the site's existing network access restrictions and use generated RPH recordings for the pilot.

Select **Open workspace** the first time you use the viewer or after your workspace expires. The landing page itself uses no workspace slot. Each browser cookie owns a separate workspace, and tabs in the same browser profile share it. Refreshing the page retains the workspace. Recordings, named views, and annotations expire together after 30 minutes of inactivity, two hours from creation, or when the backend restarts. The workspace is tied to the client address seen by IIS. Use the viewer's JSON export and import to carry a named view across sessions. The browser file picker, drop zone, and one-time folder picker use files selected by the operator. The test backend has no saved server-folder routes.

The prototype allows four concurrent workspaces and up to two per client address. Clients sharing an address share that allowance. A workspace holds up to 128 MiB of source recordings. It can also stage one recording up to 128 MiB, so allow up to 512 MiB of staging space for four workspaces. The backend checks available capacity before accepting a transfer. It decodes one completed recording at a time. If the viewer reports that the decoder is busy, wait briefly and retry. A staged transfer expires after a minute of inactivity and cannot extend beyond ten minutes or its workspace lease. The existing 128 MiB per-file and five-million plotted-sample limits also apply. Use an isolated temporary directory for the service account. Temporary workspace settings and HTTP buffering can write there. Measure process memory and proxy buffering with representative concurrent loads before production use.

Each workspace can retain up to 32,768 recorded signal entries and 4 MiB of recording metadata as encoded for the state response. Signal labels retain their exact spelling. If an upload reaches either limit, remove a recording or choose one with a smaller signal list. The chart lists up to 100 details for unavailable inputs and up to 100 for failed curve fits, with a count when additional details were omitted.

The hosted chart also counts gap placeholders and hover data against its output limit. Calculations and active filters have a separate work limit. If an analysis exceeds one of these limits, use fewer recordings or signals, or simplify the calculation or filters. The viewer keeps the complete original recordings. Each hosted workspace can save up to 64 views with a combined 512 KiB settings limit. Export views as JSON before deleting them if you want to keep a copy.

## Install from the IIS ZIP

Extract the IIS ZIP to an application directory outside the IIS site root. On Windows Server with **x64 Python 3.12** installed, create a virtual environment and install from the included wheelhouse. The server needs no package downloads for these steps.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse -r iis\requirements.txt
```

Then follow the dedicated site steps below. For a quick backend-only check from the same directory, run:

```powershell
.\.venv\Scripts\python.exe -m iis.server --origin http://127.0.0.1:8765
```

## Run the loopback test site

Run these commands in a Windows checkout with Python 3.12. The server listens on the loopback interface. Browse to [the loopback viewer](http://127.0.0.1:8765/eaf/) and open a second browser profile for the isolation test.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r iis\requirements.txt
.\.venv\Scripts\python.exe -m unittest iis.test_server -v
.\.venv\Scripts\python.exe -m iis.server --origin http://127.0.0.1:8765
```

## Run behind a dedicated IIS test site

1. On a test IIS instance, confirm that URL Rewrite and Application Request Routing are available and ARR proxying is enabled. Enabling ARR proxying affects the server. Use the existing approved test instance configuration.
2. Use a dedicated IIS site with a test HTTPS hostname and certificate. Apply the existing internal network access restrictions. Enable Anonymous Authentication for the test site and keep the test site outside production bindings. Set its physical root to an empty directory and copy [the test configuration](../iis/web.config) there. Keep the checkout, executable environment, and workspace storage outside the site's content root.
3. Under a dedicated low-privilege test Windows account, run the backend on the same host as IIS. Use the exact externally visible HTTPS origin. The backend binds to port 8765 on loopback by default. The proxy must preserve the */eaf/* path and query string and must forward the browser's Origin header. In IIS Manager, use **URL Rewrite → View Server Variables** for the test site and add HTTP_X_EAF_CLIENT_ADDRESS to the allowed list. The supplied rule always replaces that header with IIS's REMOTE_ADDR. Keep the backend on loopback and send test-site traffic directly to IIS so this address represents the client. The supplied configuration caps each HTTP request body on the dedicated test site at 2 MiB. Larger recordings are sent in parts, with a 128 MiB total file limit. Use the included IIS configuration and backend together.

   ```powershell
   .\.venv\Scripts\python.exe -m iis.server --origin https://eaf-test.example
   ```

4. Open */eaf/health* through IIS and check for HTTP 200. Open */eaf/* in Edge. In two separate profiles, select **Open workspace**, load different generated recordings, save different named views, and confirm each profile sees only its own files and views. Test legacy and VisualKB recordings, a corrupt recording in a batch, the upper upload limit, an oversized upload, PDFs and image downloads.
5. Verify idle expiry, the two-hour lease, restart behavior, and temp storage cleanup with the test account. For rollback, stop the IIS test site and backend. Restore the prior test-site configuration if it was changed. Production IIS and its bindings are outside this procedure.

See [Microsoft's guide to ARR and URL Rewrite](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/reverse-proxy-with-url-rewrite-v2-and-application-request-routing) and [IIS request limits](https://learn.microsoft.com/en-us/iis/configuration/system.webserver/security/requestfiltering/requestlimits/).

The backend runs on Waitress. The desktop launcher continues to use its local engine and its own settings. Set up a managed Windows service only when moving beyond this foreground test.

## Additional workspace limits

Each workspace can retain up to 256 distinct recordings within its 128 MiB source budget. Remove an open recording to free a slot. The hosted work budget counts each calculated result per sample, including formulas that only contain a number.
