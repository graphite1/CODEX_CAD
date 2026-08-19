import { requestFreeCAD } from "./freecad-client.mjs";

const raw = process.argv[2];
if (!raw) {
  console.error('Usage: node src/cli.mjs \'{"action":"ping"}\'');
  process.exit(2);
}

try {
  const result = await requestFreeCAD(JSON.parse(raw));
  console.log(JSON.stringify(result, null, 2));
} catch (error) {
  console.error(error.message);
  process.exit(1);
}
