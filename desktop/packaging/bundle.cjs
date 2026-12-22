// Build the Electron application without bundling developer files or credentials.
const fs = require("node:fs");
const path = require("node:path");
const asar = require("@electron/asar");
const os = require("node:os");
const root = path.resolve(__dirname, "..");

async function bundle() {
  const dest = process.argv[2];
  if (!dest || fs.existsSync(dest)) throw Error("Provide a new app.asar output path");
  require("../browser/index.cjs").loadObservationResources();
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), "joborbit-asar-"));
  try {
    const pkg = require("../package.json");
    const {name, version, main, dependencies, author} = pkg;
    fs.writeFileSync(path.join(temp, "package.json"), JSON.stringify({name, version, main, dependencies, author}));
    const copy = rel => fs.cpSync(path.join(root, rel), path.join(temp, rel), {recursive:true});
    for (const name of fs.readdirSync(path.join(root, "src"))) {
      if (name.endsWith(".ts") && !name.endsWith(".d.ts")) copy("dist/" + name.slice(0,-3) + ".js");
    }
    for (const rel of ["renderer/index.html","renderer/shell.js","renderer/styles.css","node_modules/ws"]) copy(rel);
    await asar.createPackage(temp, dest);
    for (const rel of [main, "renderer/index.html","dist/preload.js","node_modules/ws/index.js"]) {
      if (!asar.extractFile(dest, path.normalize(rel)).length) throw Error("Missing " + rel);
    }
  } finally {
    fs.rmSync(temp, {recursive:true, force:true});
  }
}
bundle().catch(err => { console.error(err); process.exitCode = 1; });
