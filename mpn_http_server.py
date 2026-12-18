#!/usr/bin/env python3
# ==============================================================================
#  MPN static HTTP server — serves Dashboard.html from /app
#  Prefix-aware: strips a leading /dashboard path segment so that Cloudflare
#  Tunnel routes which forward the FULL path work without URL-rewrite rules:
#    https://mpn.vihokai.com/dashboard/Dashboard.html  ->  /Dashboard.html
#    https://mpn.vihokai.com/dashboard/                ->  /Dashboard.html
#  Other paths (e.g. /Dashboard.html directly) keep working unchanged.
# ==============================================================================
import http.server
import os
import sys

PORT = int(os.environ.get("MPN_HTTP_PORT", "9005"))
PREFIX = "/dashboard"


class PrefixHandler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        if path == PREFIX or path.startswith(PREFIX + "/"):
            rest = path[len(PREFIX):]
            if rest in ("", "/"):
                rest = "/Dashboard.html"
            path = rest
        return super().translate_path(path)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    server = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), PrefixHandler)
    print("MPN static HTTP server listening on 0.0.0.0:%d (prefix %s tolerated)"
          % (PORT, PREFIX), flush=True)
    server.serve_forever()
