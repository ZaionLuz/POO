// Copia o PWA (src/web/mobile) para www/ e grava a URL do servidor online.
// Uso: FANTASY_API=https://seu-servidor.com npm run build
const fs = require("fs");
const path = require("path");

const src = path.join(__dirname, "..", "src", "web", "mobile");
const dst = path.join(__dirname, "www");
const api = (process.env.FANTASY_API || "").replace(/\/$/, "");
if (!/^https:\/\//.test(api)) {
  console.error("Defina FANTASY_API com a URL https do servidor (ex.: https://fantasy.exemplo.com).");
  process.exit(1);
}
fs.rmSync(dst, { recursive: true, force: true });
fs.cpSync(src, dst, { recursive: true });
fs.writeFileSync(path.join(dst, "config.js"), `window.FANTASY_API = ${JSON.stringify(api)};\n`);
console.log(`www/ pronto (API: ${api})`);
