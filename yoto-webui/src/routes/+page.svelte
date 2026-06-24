<script lang="ts">
  import { goto } from "$app/navigation";
  import { tokenStore, clientIdStore } from "$lib/stores";
  import { YotoSDK } from "yoto-sdk";
  import { onMount } from "svelte";

  let clientId = "";
  let loading = false;
  let error = "";
  let deviceCodeResponse: { verificationUriComplete: string; userCode: string; deviceCode: string } | null = null;
  let pollInterval: ReturnType<typeof setInterval> | null = null;

  onMount(() => {
    clientIdStore.subscribe((v) => (clientId = v));
    const unsub = tokenStore.subscribe((t) => {
      if (t) goto("/dashboard");
    });
    return () => {
      unsub();
      if (pollInterval) clearInterval(pollInterval);
    };
  });

  async function startAuth() {
    if (!clientId.trim()) {
      error = "Client ID is required";
      return;
    }
    error = "";
    loading = true;
    clientIdStore.set(clientId);

    try {
      const sdk = new YotoSDK();
      const res = await sdk.auth.startDeviceCodeFlow({ clientId });
      deviceCodeResponse = {
        verificationUriComplete: res.verificationUriComplete,
        userCode: res.userCode,
        deviceCode: res.deviceCode,
      };
      startPolling(clientId, res.deviceCode);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  function startPolling(cid: string, dcode: string) {
    const sdk = new YotoSDK();
    pollInterval = setInterval(async () => {
      try {
        const token = await sdk.auth.completeDeviceCodeFlow({
          clientId: cid,
          deviceCode: dcode,
        });
        if (pollInterval) clearInterval(pollInterval);
        const expiresAt = Date.now() + token.expiresIn * 1000;
        tokenStore.set({
          accessToken: token.accessToken,
          refreshToken: token.refreshToken,
          expiresAt,
        });
        goto("/dashboard");
      } catch (e) {
        // authorization_pending is expected; ignore it
        const msg = e instanceof Error ? e.message : "";
        if (!msg.includes("pending") && !msg.includes("slow_down")) {
          error = msg;
          if (pollInterval) clearInterval(pollInterval);
        }
      }
    }, 5000);
  }

  function cancelAuth() {
    if (pollInterval) clearInterval(pollInterval);
    deviceCodeResponse = null;
    error = "";
  }
</script>

<div class="flex items-center justify-center min-h-screen bg-gray-50">
  <div class="w-full max-w-md p-8 bg-white rounded-2xl shadow-lg">
    <div class="text-center mb-8">
      <div class="w-16 h-16 bg-yoto-blue/10 rounded-2xl flex items-center justify-center mx-auto mb-4">
        <span class="text-3xl">🎧</span>
      </div>
      <h1 class="text-2xl font-bold text-gray-900">Yoto Explorer</h1>
      <p class="text-gray-500 mt-2">Connect to your Yoto account to explore the API</p>
    </div>

    {#if !deviceCodeResponse}
      <div class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Client ID</label>
          <input
            type="text"
            bind:value={clientId}
            placeholder="your_client_id"
            class="w-full px-4 py-2.5 border border-gray-300 rounded-lg focus:ring-2 focus:ring-yoto-blue focus:border-yoto-blue outline-none transition-all"
          />
          <p class="text-xs text-gray-500 mt-1">Get one at <a href="https://yoto.dev" target="_blank" class="text-yoto-blue hover:underline">yoto.dev</a></p>
        </div>

        {#if error}
          <div class="p-3 bg-red-50 text-red-700 text-sm rounded-lg">{error}</div>
        {/if}

        <button
          on:click={startAuth}
          disabled={loading}
          class="w-full py-2.5 bg-yoto-blue text-white font-medium rounded-lg hover:bg-yoto-blue/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {loading ? "Starting..." : "Connect to Yoto"}
        </button>
      </div>
    {:else}
      <div class="space-y-6">
        <div class="text-center">
          <p class="text-sm text-gray-600 mb-2">Open this URL on your phone or computer:</p>
          <a
            href={deviceCodeResponse.verificationUriComplete}
            target="_blank"
            class="inline-block px-4 py-2 bg-gray-100 text-yoto-blue font-mono text-sm rounded-lg hover:bg-gray-200 transition-colors break-all"
          >
            {deviceCodeResponse.verificationUriComplete}
          </a>
          <p class="text-xs text-gray-500 mt-2">User code: <span class="font-mono font-bold">{deviceCodeResponse.userCode}</span></p>
        </div>

        <div class="flex items-center justify-center gap-2 text-sm text-gray-500">
          <span class="w-2 h-2 bg-yoto-blue rounded-full animate-pulse"></span>
          Waiting for authorization...
        </div>

        <button
          on:click={cancelAuth}
          class="w-full py-2.5 border border-gray-300 text-gray-700 font-medium rounded-lg hover:bg-gray-50 transition-colors"
        >
          Cancel
        </button>
      </div>
    {/if}
  </div>
</div>
