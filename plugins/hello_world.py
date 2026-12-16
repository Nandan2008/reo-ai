"""Example drop-in plugin for Reo."""

from reo.plugins.api import Permission, PluginContext, tool

PLUGIN = {
    "name": "hello_world",
    "version": "0.1.0",
    "api": 1,
    "description": "Minimal example plugin that greets the user.",
    "permissions": [Permission.TTS],
}


def setup(ctx: PluginContext) -> None:
    @tool(
        name="hello_world.say",
        description="Return a friendly greeting phrase.",
        permissions=[Permission.TTS],
        destructive=False,
    )
    def say(text: str = "Hello from Reo plugins!") -> str:
        ctx.log(f"say: {text}")
        return f"Hello: {text}"
