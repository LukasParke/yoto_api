<script lang="ts">
  import { onMount } from "svelte";
  import { goto } from "$app/navigation";
  import { tokenStore, devicesStore, playerStatusStore } from "$lib/stores";
  import { createSDK } from "$lib/yoto";

  let loading = true;
  let error = "";

  onMount(async () => {
    const token = $tokenStore;
    if (!token) {
      goto("/");
      return;
    }

    try {
      const sdk = createSDK(token.accessToken);
      const { devices } = await sdk.devices.list();
      devicesStore.set(devices);

      // Fetch status for each device
      for (const device of devices) {
        try {
          const { status } = await sdk.players.getStatus({ deviceId: device.deviceId });
          playerStatusStore.update((s) => ({ ...s, [device.deviceId]: status }));
        } catch {
          // Status endpoint may not be available without scope
        }
      }
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  });

  function getBatteryColor(level: number | null | undefined): string {
    if (level == null) return "bg-gray-300";
    if (level > 50) return "bg-green-500";
    if (level > 20) return "bg-yellow-500";
    return "bg-red-500";
  }
</script>

<div class="p-8">
  <div class="mb-8">
    <h2 class="text-2xl font-bold text-gray-900">Dashboard</h2>
    <p class="text-gray-500 mt-1">Your Yoto players</p>
  </div>

  {#if loading}
    <div class="flex items-center justify-center h-64">
      <div class="w-8 h-8 border-2 border-yoto-blue border-t-transparent rounded-full animate-spin"></div>
    </div>
  {:else if error}
    <div class="p-4 bg-red-50 text-red-700 rounded-lg">{error}</div>
  {:else if $devicesStore.length === 0}
    <div class="text-center py-16">
      <span class="text-4xl">📭</span>
      <p class="text-gray-500 mt-4">No devices found on this account.</p>
    </div>
  {:else}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {#each $devicesStore as device}
        {@const status = $playerStatusStore[device.deviceId]}
        <a
          href={`/players/${device.deviceId}`}
          class="block bg-white rounded-xl border border-gray-200 p-6 hover:shadow-md hover:border-yoto-blue/30 transition-all"
        >
          <div class="flex items-start justify-between mb-4">
            <div>
              <h3 class="font-semibold text-gray-900">{device.name}</h3>
              <p class="text-sm text-gray-500">{device.deviceFamily ?? "Unknown model"} · {device.deviceType ?? "?"}</p>
            </div>
            <span
              class="w-2.5 h-2.5 rounded-full {device.online ? 'bg-green-500' : 'bg-gray-300'}"
              title={device.online ? "Online" : "Offline"}
            ></span>
          </div>

          {#if status}
            <div class="space-y-3">
              {#if status.batteryLevelPercentage != null}
                <div>
                  <div class="flex justify-between text-xs text-gray-500 mb-1">
                    <span>Battery</span>
                    <span>{status.batteryLevelPercentage}%</span>
                  </div>
                  <div class="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
                    <div
                      class="h-full rounded-full {getBatteryColor(status.batteryLevelPercentage)}"
                      style="width: {status.batteryLevelPercentage}%"
                    ></div>
                  </div>
                </div>
              {/if}

              {#if status.wifiStrength != null}
                <div class="flex items-center gap-2 text-sm text-gray-600">
                  <span>📶</span>
                  <span>{status.wifiStrength} dBm</span>
                </div>
              {/if}

              {#if status.activeCard}
                <div class="flex items-center gap-2 text-sm">
                  <span>💿</span>
                  <span class="text-yoto-blue font-medium truncate">{status.activeCard}</span>
                </div>
              {/if}

              {#if status.userVolumePercentage != null}
                <div class="flex items-center gap-2 text-sm text-gray-600">
                  <span>🔊</span>
                  <span>{status.userVolumePercentage}%</span>
                </div>
              {/if}
            </div>
          {:else}
            <p class="text-sm text-gray-400 italic">Status unavailable (missing scope)</p>
          {/if}
        </a>
      {/each}
    </div>
  {/if}
</div>
