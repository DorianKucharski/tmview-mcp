# tmview-mcp

An MCP server that lets an AI assistant search registered and pending trade marks.
It uses the official [TMview Search API](https://dev.euipo.europa.eu/product/tmview-search_100) of EUIPO, the trade mark office of the European Union.

This is an unofficial project. It is not made or approved by EUIPO.

## Tools

| Tool | What it does |
|---|---|
| `search_trademarks` | Finds marks by name, owner, Nice class, country, office, status or application date |
| `get_trademark` | Returns the full record of one mark |
| `get_trademark_image` | Returns the logo of one mark |

Nice classes are the 45 international groups of goods and services. For example, 9 covers software and 42 covers IT services.

A search returns only live marks by default, which means pending and registered ones.
Use `countries` to check where a mark is protected. `PL` also finds EU trade marks, because they are valid in Poland.
Use `offices` to check only where a mark was filed.

## What is not covered

The API has data from EUIPO and from the national and regional offices of the EU.
Offices outside the EU are not searched, and international registrations held by WIPO may be missing.
An empty result does not prove that a name is free, and nothing here is legal advice.

## Setup

1. Create an EUIPO account and register an app in the [API portal](https://dev.euipo.europa.eu/).
2. Subscribe the app to TMview Search. EUIPO has to approve the subscription.
3. Add the server to your MCP client with the client id and secret of the app:

```json
{
  "mcpServers": {
    "tmview": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/DorianKucharski/tmview-mcp@v0.1.0", "tmview-mcp"],
      "env": {
        "TMVIEW_CLIENT_ID": "<client id>",
        "TMVIEW_CLIENT_SECRET": "<client secret>"
      }
    }
  }
}
```

Add `"--environment", "sandbox"` to `args` to use the EUIPO sandbox. It needs its own app, and its data is only for tests.

## Development

```bash
uv sync
uv run python -m unittest
```
