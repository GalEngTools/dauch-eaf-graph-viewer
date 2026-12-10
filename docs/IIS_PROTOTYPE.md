# EAF viewer IIS prototype

This test deployment serves the existing viewer at */eaf/* and runs the Python engine behind IIS. It uses anonymous access on a dedicated test site. Follow the site's existing network access restrictions and use generated RPH recordings for the pilot.

Each browser cookie owns a separate workspace. Tabs in the same browser profile share it. Refreshing the page retains the workspace. Recordings, named views, and annotations expire together after 30 minutes of inactivity or when the backend restarts. Use the viewer's JSON export and import to carry a named view across sessions. The browser file picker, drop zone, and one-time folder picker use files selected by the operator. The test backend has no saved server-folder routes.

The prototype allows four concurrent workspaces and 128 MiB of source recordings per workspace. The existing 128 MiB per-file and five-million plotted-sample limits also apply. These limits measure input size and plot size. Process memory and proxy buffering still need to be measured with representative concurrent loads before production use. Use an isolated temporary directory for the service account. Temporary workspace settings and HTTP buffering can write there.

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
3. Under a dedicated low-privilege test Windows account, run the backend on the same host as IIS. Use the exact externally visible HTTPS origin. The backend binds to port 8765 on loopback by default. The proxy must preserve the */eaf/* path and query string and must forward the browser's Origin header. The supplied configuration sets the 128 MiB IIS request limit specifically for */eaf/*.

   ```powershell
   .\.venv\Scripts\python.exe -m iis.server --origin https://eaf-test.example
   ```

4. Open */eaf/health* through IIS and check for HTTP 200. Open */eaf/* in Edge. In two separate profiles, load different generated recordings, save different named views, and confirm each profile sees only its own files and views. Test legacy and VisualKB recordings, a corrupt recording in a batch, the upper upload limit, an oversized upload, PDFs and image downloads.
5. Verify idle expiry, restart behavior, and temp storage cleanup with the test account. For rollback, stop the IIS test site and backend. Restore the prior test-site configuration if it was changed. Production IIS and its bindings are outside this procedure.

See [Microsoft's guide to ARR and URL Rewrite](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/reverse-proxy-with-url-rewrite-v2-and-application-request-routing) and [IIS request limits](https://learn.microsoft.com/en-us/iis/configuration/system.webserver/security/requestfiltering/requestlimits/).

The backend runs on Waitress. The desktop launcher continues to use its local engine and its own settings. Set up a managed Windows service only when moving beyond this foreground test.
