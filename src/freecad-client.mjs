import net from "node:net";

const HOST = "127.0.0.1";
const PORT = 49321;

export function requestFreeCAD(payload, timeoutMs = 65_000) {
  return new Promise((resolve, reject) => {
    const socket = net.createConnection({ host: HOST, port: PORT });
    let buffer = "";

    socket.setEncoding("utf8");
    socket.setTimeout(timeoutMs);
    socket.on("connect", () => {
      socket.write(`${JSON.stringify(payload)}\n`);
    });
    socket.on("data", (chunk) => {
      buffer += chunk;
      const newline = buffer.indexOf("\n");
      if (newline < 0) return;
      const line = buffer.slice(0, newline);
      socket.end();
      try {
        const response = JSON.parse(line);
        if (!response.ok) {
          reject(new Error(response.error || "FreeCAD bridge request failed"));
          return;
        }
        resolve(response.result);
      } catch (error) {
        reject(new Error(`Invalid response from FreeCAD bridge: ${error.message}`));
      }
    });
    socket.on("timeout", () => {
      socket.destroy();
      reject(new Error("Timed out waiting for the FreeCAD bridge"));
    });
    socket.on("error", (error) => {
      reject(
        new Error(
          `Cannot reach FreeCAD on ${HOST}:${PORT}. Open FreeCAD and start freecad_bridge.py. ${error.message}`,
        ),
      );
    });
  });
}
