import { McpServer } from "@modelcontextprotocol/server";
import { StdioServerTransport } from "@modelcontextprotocol/server/stdio";
import * as z from "zod/v4";

import { requestFreeCAD } from "./freecad-client.mjs";


const server = new McpServer({
  name: "freecad-codex-bridge",
  version: "0.1.0",
});

function textResult(result) {
  return {
    content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
    structuredContent: result,
  };
}

server.registerTool(
  "freecad_ping",
  {
    title: "Check FreeCAD connection",
    description: "Check that the open FreeCAD window and its local bridge are reachable.",
    inputSchema: {},
  },
  async () => textResult(await requestFreeCAD({ action: "ping" })),
);

server.registerTool(
  "freecad_create_test_part",
  {
    title: "Create safe FreeCAD test part",
    description: "Create or replace the dimensions of a simple box with one through-hole.",
    inputSchema: {
      length: z.number().positive().optional().describe("Part length in millimeters"),
      width: z.number().positive().optional().describe("Part width in millimeters"),
      height: z.number().positive().optional().describe("Part height in millimeters"),
      holeDiameter: z.number().positive().optional().describe("Through-hole diameter in millimeters"),
    },
  },
  async (input) =>
    textResult(await requestFreeCAD({ action: "create_test_part", ...input })),
);

server.registerTool(
  "freecad_update_test_part",
  {
    title: "Update FreeCAD test part",
    description: "Change the safe test part dimensions or extend its length by a delta.",
    inputSchema: {
      length: z.number().positive().optional().describe("New total length in millimeters"),
      lengthDelta: z.number().optional().describe("Amount to add to the current length in millimeters"),
      width: z.number().positive().optional().describe("New width in millimeters"),
      height: z.number().positive().optional().describe("New height in millimeters"),
      holeDiameter: z.number().positive().optional().describe("New hole diameter in millimeters"),
    },
  },
  async (input) =>
    textResult(await requestFreeCAD({ action: "update_test_part", ...input })),
);

server.registerTool(
  "freecad_model_info",
  {
    title: "Read FreeCAD model information",
    description: "Return documents, objects, known dimensions, and solid volume from the active model.",
    inputSchema: {},
  },
  async () => textResult(await requestFreeCAD({ action: "model_info" })),
);

server.registerTool(
  "freecad_export_stl",
  {
    title: "Export FreeCAD object to STL",
    description: "Export an object from the active FreeCAD document into the bridge output folder.",
    inputSchema: {
      objectName: z.string().optional().describe("FreeCAD internal object name; defaults to TestPart"),
      fileName: z.string().optional().describe("Relative .stl path inside the bridge output folder"),
    },
  },
  async (input) => textResult(await requestFreeCAD({ action: "export_stl", ...input })),
);

server.registerTool(
  "freecad_run_macro",
  {
    title: "Run a workspace FreeCAD macro",
    description: "Run a reviewed Python macro stored in the bridge commands folder.",
    inputSchema: {
      macroFile: z.string().describe("Relative .py file name inside the commands folder"),
    },
  },
  async (input) => textResult(await requestFreeCAD({ action: "run_macro", ...input })),
);

const transport = new StdioServerTransport();
await server.connect(transport);
