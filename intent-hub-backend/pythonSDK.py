from intent_hub_cli import IntentHubClient

client = IntentHubClient(
    endpoint="http://127.0.0.1:5000",
    access_code="***REMOVED***",
)

print(client.whoami())
print(client.route("帮我整理 wiki"))
print(client.dispatch("帮我整理 wiki"))
