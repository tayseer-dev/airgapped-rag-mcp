# Security policy

## Design assumptions

- The server is reachable only over a direct Ethernet cable (or a network you trust). The **MCP server has no authentication**: anyone who can reach port 8765 can search all documents.
- Qdrant and Ollama listen on `127.0.0.1` only. Samba accepts only `192.168.50.x` by default.
- Text that Claude retrieves becomes part of the Claude conversation. The full documents stay on the server.

See the Security section of the README and [docs/OPERATIONS.md](docs/OPERATIONS.md#firewall-recommended) for the recommended firewall setup.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Use GitHub's private vulnerability reporting: the repository's **Security** tab → **Report a vulnerability**. Include the steps to reproduce and the impact. You will get a reply as soon as possible.
