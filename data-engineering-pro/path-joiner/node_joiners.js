// Node's own path and URL joiners for explore.py. Reads {paths:[[base,name]], urls:[[base,ref]]} on stdin.
const path = require("path");
let buf = "";
process.stdin.on("data", (d) => (buf += d));
process.stdin.on("end", () => {
  const { paths, urls } = JSON.parse(buf);
  const out = {
    paths: paths.map(([b, u]) => ({
      "node path.join": path.posix.join(b, u),
      "node path.resolve": path.posix.resolve(b, u),
      "node path.win32.join": path.win32.join(b, u),
    })),
    urls: urls.map(([b, u]) => new URL(u, b).href),
  };
  process.stdout.write(JSON.stringify(out));
});
