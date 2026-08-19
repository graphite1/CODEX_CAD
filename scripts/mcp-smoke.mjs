import { Client } from "@modelcontextprotocol/client";
import { StdioClientTransport } from "@modelcontextprotocol/client/stdio";


const transport = new StdioClientTransport({
  command: process.execPath,
  args: [new URL("../src/server.mjs", import.meta.url).pathname.replace(/^\/(.:)/, "$1")],
});
const client = new Client({ name: "freecad-bridge-smoke-test", version: "0.1.0" });

try {
  await client.connect(transport);
  const tools = await client.listTools();
  const ping = await client.callTool({ name: "freecad_ping", arguments: {} });
  if (ping.isError || !ping.structuredContent) {
    const detail = ping.content
      ?.filter((item) => item.type === "text")
      .map((item) => item.text)
      .join("\n");
    throw new Error(detail || "freecad_ping did not return structured content");
  }
  console.log(
    JSON.stringify(
      {
        tools: tools.tools.map((tool) => tool.name),
        ping: ping.structuredContent,
      },
      null,
      2,
    ),
  );
} finally {
  await client.close();
}
