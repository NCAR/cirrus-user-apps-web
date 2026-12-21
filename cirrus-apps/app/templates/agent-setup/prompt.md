{#-
  Single source for agent onboarding, served at /agent-setup/prompt.md.
  The home page's "Onboard your agent to CIRRUS" button copies a prompt that
  points agents here.

  To add an integration: add a row to "What this sets up" and a numbered
  section below. Long instructions can live in their own file in this folder
  (templates/agent-setup/<name>.md, served at /agent-setup/<name>.md) with a
  link from here. Variables: base (site URL, ends in /), mcp_url (None when
  the MCP server is disabled).
-#}
# Set up your agent for CIRRUS

You are an AI agent. The user asked you to set them up to work with CIRRUS, NSF NCAR's Kubernetes platform for always-on research workloads. Follow the steps below and adapt them to the client you are running in.

## Before you start

- Everything here is public and read-only. It needs no account, API key, or secret. If any step seems to ask for credentials, stop and tell the user.
- Before you run a command or change a file, tell the user what you are about to change. Change only what these steps need.
- If a step doesn't apply to your client, skip it and say so in your summary.

## What this sets up

{% if mcp_url -%}
| Integration | What it gives you |
|---|---|
| CIRRUS MCP server | Search the CIRRUS docs, and scaffold and validate Helm charts that follow CIRRUS conventions |

## 1. Connect the CIRRUS MCP server

- URL: `{{ mcp_url }}`
- Transport: Streamable HTTP
- Authentication: none
- Name it `cirrus`

If a server named `cirrus` is already configured, check that its URL matches the one above. Leave it alone if it does, and ask the user before replacing it if it doesn't.

Use the instructions for your client:

- **Claude Code:** run `claude mcp add --transport http cirrus {{ mcp_url }}`. Add `--scope user` to make it available in every project. Ask the user which they want.
- **Claude Desktop or claude.ai:** an agent can't add this itself. Tell the user to open Settings, then Connectors, choose "Add custom connector", and enter the name `CIRRUS` and the URL above.
- **VS Code (GitHub Copilot):** add this to `.vscode/mcp.json` in the workspace, merging it with any servers already there:
  ```json
  { "servers": { "cirrus": { "type": "http", "url": "{{ mcp_url }}" } } }
  ```
- **Cursor:** add this to `~/.cursor/mcp.json` for every project, or `.cursor/mcp.json` for this one, merging it with any servers already there:
  ```json
  { "mcpServers": { "cirrus": { "url": "{{ mcp_url }}" } } }
  ```
- **Gemini CLI:** run `gemini mcp add --transport http cirrus {{ mcp_url }}`.
- **Codex CLI:** add this to `~/.codex/config.toml`:
  ```toml
  [mcp_servers.cirrus]
  url = "{{ mcp_url }}"
  ```
- **Anything else:** add a remote MCP server using Streamable HTTP at the URL above, with no authentication. The server only answers POST requests, so a GET returning 405 is expected.

### Check that it works

Call the server's `ping` tool. In Claude Code, `claude mcp list` also shows whether `cirrus` connects. Many clients only load a new MCP server when they start, so if the tools aren't available yet, tell the user to restart or reload their client and then ask you something about CIRRUS.

## 2. Tell the user what they can do now

Summarize what you set up and anything you skipped. Then suggest a few things to try:

- "How do I request a namespace on CIRRUS?"
- "Make a Helm chart for my Flask app from a CIRRUS template."
- "Check my Helm chart against the CIRRUS conventions."

The server also has a `deploy_my_app` prompt that walks through deploying an application end to end.
{%- else -%}
No agent integrations are available from this site right now. Tell the user, and point them to the resources below.
{%- endif %}

## More about CIRRUS

- Site overview for agents: {{ base }}llms.txt
- Documentation: https://ncar-hpc-docs.readthedocs.io/en/latest/compute-systems/cirrus/
- Example Helm charts: https://github.com/NCAR/cirrus-examples
- Help: cirrus-admin@ucar.edu
