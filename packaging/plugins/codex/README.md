# Moult for Codex

Install Moult, put it on `PATH`, and run `moult init` if you need a first store.
Register the catalog with `codex plugin marketplace add papaonlegs/moult`.
Use the Moult catalog in the ChatGPT desktop app's Plugins directory to install
Moult. In Codex, use `/hooks` to review and trust its hooks.

If you ran `moult setup codex`, undo it with `moult setup codex --undo` before
enabling the plugin so the hooks only run once.

[OpenAI plugin and marketplace documentation](https://developers.openai.com/plugins/build/plugins)
