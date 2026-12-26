from dify_plugin import DifyPluginEnv, Plugin

# One call waits up to 4 minutes for answers, and reading them comes on top.
plugin = Plugin(DifyPluginEnv(MAX_REQUEST_TIMEOUT=300))

if __name__ == "__main__":
    plugin.run()
