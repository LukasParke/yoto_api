<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import { page } from "$app/stores";
  import { goto } from "$app/navigation";
  import {
    tokenStore,
    devicesStore,
    playerStatusStore,
    playerEventsStore,
    mqttConnectedStore,
    mqttEventsStore,
  } from "$lib/stores";
  import { createSDK } from "$lib/yoto";
  import type { PlayerConfig, Alarm, Device, YotoSDK, YotoMQTT } from "yoto-sdk";

  const rawDeviceId = $page.params.deviceId;
  const deviceId = rawDeviceId ?? "";
  let device: Device | undefined;
  let loading = true;
  let error = "";
  let activeTab: "status" | "config" | "controls" | "events" = "status";

  function setTab(tab: "status" | "config" | "controls" | "events") {
    activeTab = tab;
  }

  const tabs: Array<{ id: "status" | "config" | "controls" | "events"; label: string }> = [
    { id: "status", label: "Status" },
    { id: "config", label: "Configuration" },
    { id: "controls", label: "Controls" },
    { id: "events", label: "MQTT Events" },
  ];

  // Config form state
  let configForm: Partial<PlayerConfig> = {};
  let savingConfig = false;

  // Controls
  let cardIdToPlay = "";
  let chapterKey = "";
  let volumeValue = 50;
  let r = 64, g = 191, b = 217;

  // MQTT
  let mqttClient: YotoMQTT | null = null;
  let mqttLog: Array<{ ts: Date; type: string; data: unknown }> = [];

  function parseConfigBool(value: unknown): boolean | undefined {
    if (value == null) return undefined;
    if (typeof value === "boolean") return value;
    return String(value) === "1";
  }

  onMount(async () => {
    if (!deviceId) {
      goto("/");
      return;
    }
    const token = $tokenStore;
    if (!token) {
      goto("/");
      return;
    }

    device = $devicesStore.find((d) => d.deviceId === deviceId);
    if (!device) {
      try {
        const sdk = createSDK(token.accessToken);
        const { devices } = await sdk.devices.list();
        devicesStore.set(devices);
        device = devices.find((d) => d.deviceId === deviceId);
      } catch (e) {
        error = e instanceof Error ? e.message : String(e);
        loading = false;
        return;
      }
    }

    await refreshStatus();
    await refreshConfig();
    loading = false;
  });

  onDestroy(() => {
    if (mqttClient) {
      mqttClient.disconnect().catch(() => {});
      mqttClient = null;
      mqttConnectedStore.set(false);
    }
  });

  async function refreshStatus() {
    const token = $tokenStore;
    if (!token || !deviceId) return;
    try {
      const sdk = createSDK(token.accessToken);
      const { status } = await sdk.players.getStatus({ deviceId });
      playerStatusStore.update((s) => ({ ...s, [deviceId]: status }));
    } catch {
      // Fallback to config status
      try {
        const sdk = createSDK(token.accessToken);
        const { device: d } = await sdk.players.getConfig({ deviceId });
        if (d.status) {
          playerStatusStore.update((s) => ({
            ...s,
            [deviceId]: {
              deviceId,
              batteryLevelPercentage: d.status?.batteryLevel ?? null,
              wifiStrength: d.status?.wifiStrength ?? null,
              activeCard: d.status?.activeCard ?? null,
              isCharging: d.status?.charging != null ? d.status.charging !== 0 : null,
              userVolumePercentage: d.status?.userVolume ?? null,
              isOnline: d.online ?? null,
            },
          }));
        }
      } catch {}
    }
  }

  async function refreshConfig() {
    const token = $tokenStore;
    if (!token || !deviceId) return;
    try {
      const sdk = createSDK(token.accessToken);
      const { device: d } = await sdk.players.getConfig({ deviceId });
      configForm = {
        dayTime: d.config?.dayTime,
        dayAmbientColour: d.config?.ambientColour,
        dayMaxVolumeLimit: d.config?.maxVolumeLimit != null ? Number(d.config.maxVolumeLimit) : undefined,
        daySoundsOff: parseConfigBool(d.config?.daySoundsOff),
        nightTime: d.config?.nightTime,
        nightAmbientColour: d.config?.nightAmbientColour,
        nightMaxVolumeLimit: d.config?.nightMaxVolumeLimit != null ? Number(d.config.nightMaxVolumeLimit) : undefined,
        nightSoundsOff: parseConfigBool(d.config?.nightSoundsOff),
        repeatAll: parseConfigBool(d.config?.repeatAll),
        bluetoothEnabled: parseConfigBool(d.config?.bluetoothEnabled),
        shutdownTimeout: d.config?.shutdownTimeout != null ? Number(d.config.shutdownTimeout) : undefined,
        displayDimTimeout: d.config?.displayDimTimeout != null ? Number(d.config.displayDimTimeout) : undefined,
        hourFormat: d.config?.hourFormat != null ? Number(d.config.hourFormat) : undefined,
        systemVolume: d.config?.systemVolume != null ? Number(d.config.systemVolume) : undefined,
      };
    } catch (e) {
      console.error("Failed to load config", e);
    }
  }

  async function saveConfig() {
    const token = $tokenStore;
    if (!token) return;
    savingConfig = true;
    try {
      const sdk = createSDK(token.accessToken);
      await sdk.players.updateConfig({ deviceId, config: configForm });
      await refreshConfig();
    } catch (e) {
      alert("Failed to save config: " + (e instanceof Error ? e.message : String(e)));
    } finally {
      savingConfig = false;
    }
  }

  async function connectMQTT() {
    const token = $tokenStore;
    if (!token) return;
    if (mqttClient?.isConnected) return;

    try {
      const sdk = createSDK(token.accessToken);
      mqttClient = sdk.createMQTTClient(token.accessToken);
      await mqttClient.connect([deviceId], {
        onPlayerUpdate: (_pid, event) => {
          playerEventsStore.update((s) => ({ ...s, [deviceId]: event }));
          mqttLog = [...mqttLog.slice(-99), { ts: new Date(), type: "event", data: event }];
        },
        onStatusUpdate: (_pid, status) => {
          playerStatusStore.update((s) => ({
            ...s,
            [deviceId]: { ...s[deviceId], ...status.fields },
          }));
          mqttLog = [...mqttLog.slice(-99), { ts: new Date(), type: "status", data: status }];
        },
        onConnection: (connected, err) => {
          mqttConnectedStore.set(connected);
          if (err) mqttLog = [...mqttLog.slice(-99), { ts: new Date(), type: "error", data: err.message }];
        },
      });
      mqttConnectedStore.set(true);
    } catch (e) {
      alert("MQTT connection failed: " + (e instanceof Error ? e.message : String(e)));
    }
  }

  async function disconnectMQTT() {
    if (mqttClient) {
      await mqttClient.disconnect();
      mqttClient = null;
      mqttConnectedStore.set(false);
    }
  }

  async function sendCommand(cmd: string) {
    if (!mqttClient?.isConnected) {
      alert("Connect to MQTT first");
      return;
    }
    try {
      switch (cmd) {
        case "play":
          await mqttClient.playCard(deviceId, cardIdToPlay, chapterKey ? { chapterKey } : undefined);
          break;
        case "pause":
          await mqttClient.pause(deviceId);
          break;
        case "resume":
          await mqttClient.resume(deviceId);
          break;
        case "stop":
          await mqttClient.stop(deviceId);
          break;
        case "volume":
          await mqttClient.setVolume(deviceId, volumeValue);
          break;
        case "ambients":
          await mqttClient.setAmbients(deviceId, r, g, b);
          break;
        case "restart":
          await mqttClient.restart(deviceId);
          break;
      }
    } catch (e) {
      alert("Command failed: " + (e instanceof Error ? e.message : String(e)));
    }
  }

  const status = $playerStatusStore[deviceId];
  const event = $playerEventsStore[deviceId];

  function formatTime(t: string | null | undefined): string {
    return t ?? "--:--";
  }
</script>

<div class="p-8">
  {#if loading}
    <div class="flex items-center justify-center h-64">
      <div class="w-8 h-8 border-2 border-yoto-blue border-t-transparent rounded-full animate-spin"></div>
    </div>
  {:else if error}
    <div class="p-4 bg-red-50 text-red-700 rounded-lg">{error}</div>
  {:else if !device}
    <div class="text-center py-16">
      <p class="text-gray-500">Device not found</p>
      <a href="/dashboard" class="text-yoto-blue hover:underline mt-2 inline-block">Back to dashboard</a>
    </div>
  {:else}
    <div class="mb-6">
      <div class="flex items-center gap-3 mb-2">
        <a href="/dashboard" class="text-gray-400 hover:text-gray-600">← Dashboard</a>
      </div>
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-2xl font-bold text-gray-900">{device.name}</h2>
          <p class="text-gray-500">{device.deviceFamily ?? "Unknown"} · {device.deviceId}</p>
        </div>
        <div class="flex items-center gap-2">
          <span class="w-2.5 h-2.5 rounded-full {device.online ? 'bg-green-500' : 'bg-gray-300'}"></span>
          <span class="text-sm text-gray-500">{device.online ? "Online" : "Offline"}</span>
        </div>
      </div>
    </div>

    <!-- Tabs -->
    <div class="border-b border-gray-200 mb-6">
      <nav class="flex gap-6">
        {#each tabs as tab}
          <button
            on:click={() => setTab(tab.id)}
            class="pb-3 text-sm font-medium border-b-2 transition-colors {activeTab === tab.id ? 'border-yoto-blue text-yoto-blue' : 'border-transparent text-gray-500 hover:text-gray-700'}"
          >
            {tab.label}
          </button>
        {/each}
      </nav>
    </div>

    <!-- Status Tab -->
    {#if activeTab === "status"}
      {@const s = $playerStatusStore[deviceId]}
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {#if s}
          <div class="bg-white rounded-xl border border-gray-200 p-5">
            <h4 class="text-sm font-medium text-gray-500 mb-3">Power</h4>
            <div class="space-y-2 text-sm">
              <div class="flex justify-between"><span>Battery</span><span class="font-medium">{s.batteryLevelPercentage ?? "?"}%</span></div>
              <div class="flex justify-between"><span>Charging</span><span class="font-medium">{s.isCharging ? "Yes" : "No"}</span></div>
              <div class="flex justify-between"><span>Power Source</span><span class="font-medium">{s.powerSource != null ? ["Battery", "V2 Dock", "USB-C", "Qi Dock"][s.powerSource] : "?"}</span></div>
            </div>
          </div>

          <div class="bg-white rounded-xl border border-gray-200 p-5">
            <h4 class="text-sm font-medium text-gray-500 mb-3">Network</h4>
            <div class="space-y-2 text-sm">
              <div class="flex justify-between"><span>SSID</span><span class="font-medium">{s.networkSsid ?? "?"}</span></div>
              <div class="flex justify-between"><span>WiFi</span><span class="font-medium">{s.wifiStrength ?? "?"} dBm</span></div>
            </div>
          </div>

          <div class="bg-white rounded-xl border border-gray-200 p-5">
            <h4 class="text-sm font-medium text-gray-500 mb-3">Playback</h4>
            <div class="space-y-2 text-sm">
              <div class="flex justify-between"><span>Active Card</span><span class="font-medium text-yoto-blue">{s.activeCard ?? "None"}</span></div>
              <div class="flex justify-between"><span>Volume</span><span class="font-medium">{s.userVolumePercentage ?? "?"}%</span></div>
              <div class="flex justify-between"><span>Card State</span><span class="font-medium">{s.cardInsertionState != null ? ["None", "Physical", "Remote", "Streaming"][s.cardInsertionState] : "?"}</span></div>
            </div>
          </div>

          {#if $playerEventsStore[deviceId]}
            {@const e = $playerEventsStore[deviceId]}
            <div class="bg-white rounded-xl border border-gray-200 p-5 md:col-span-2 lg:col-span-3">
              <h4 class="text-sm font-medium text-gray-500 mb-3">Live Event</h4>
              <div class="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                <div><span class="text-gray-400">Status</span><p class="font-medium">{e.playbackStatus ?? "?"}</p></div>
                <div><span class="text-gray-400">Card</span><p class="font-medium">{e.cardId ?? "None"}</p></div>
                <div><span class="text-gray-400">Track</span><p class="font-medium">{e.trackTitle ?? e.trackKey ?? "?"}</p></div>
                <div><span class="text-gray-400">Position</span><p class="font-medium">{e.position != null ? `${e.position}s` : "?"}</p></div>
                <div><span class="text-gray-400">Chapter</span><p class="font-medium">{e.chapterTitle ?? e.chapterKey ?? "?"}</p></div>
                <div><span class="text-gray-400">Volume</span><p class="font-medium">{e.volume ?? "?"} / {e.volumeMax ?? 16}</p></div>
                <div><span class="text-gray-400">Sleep Timer</span><p class="font-medium">{e.sleepTimerActive ? `${e.sleepTimerSeconds}s` : "Off"}</p></div>
                <div><span class="text-gray-400">Streaming</span><p class="font-medium">{e.streaming ? "Yes" : "No"}</p></div>
              </div>
            </div>
          {/if}
        {:else}
          <div class="col-span-full text-center py-12 text-gray-400">
            <p>No status available. Try refreshing or check your OAuth scopes.</p>
            <button on:click={refreshStatus} class="mt-2 text-yoto-blue hover:underline">Refresh</button>
          </div>
        {/if}
      </div>
    {/if}

    <!-- Config Tab -->
    {#if activeTab === "config"}
      <div class="bg-white rounded-xl border border-gray-200 p-6 max-w-2xl">
        <h3 class="font-semibold text-gray-900 mb-4">Player Settings</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Day Time</label>
            <input type="time" bind:value={configForm.dayTime} class="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Night Time</label>
            <input type="time" bind:value={configForm.nightTime} class="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Day Ambient Color</label>
            <div class="flex gap-2">
              <input type="color" bind:value={configForm.dayAmbientColour} class="h-10 w-10 rounded border border-gray-300" />
              <input type="text" bind:value={configForm.dayAmbientColour} class="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm" />
            </div>
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Night Ambient Color</label>
            <div class="flex gap-2">
              <input type="color" bind:value={configForm.nightAmbientColour} class="h-10 w-10 rounded border border-gray-300" />
              <input type="text" bind:value={configForm.nightAmbientColour} class="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm" />
            </div>
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Day Max Volume</label>
            <input type="number" bind:value={configForm.dayMaxVolumeLimit} min="0" max="16" class="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Night Max Volume</label>
            <input type="number" bind:value={configForm.nightMaxVolumeLimit} min="0" max="16" class="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div class="flex items-center gap-3">
            <input type="checkbox" bind:checked={configForm.daySoundsOff} class="w-5 h-5" />
            <label class="text-sm text-gray-700">Day Sounds Off</label>
          </div>
          <div class="flex items-center gap-3">
            <input type="checkbox" bind:checked={configForm.nightSoundsOff} class="w-5 h-5" />
            <label class="text-sm text-gray-700">Night Sounds Off</label>
          </div>
          <div class="flex items-center gap-3">
            <input type="checkbox" bind:checked={configForm.repeatAll} class="w-5 h-5" />
            <label class="text-sm text-gray-700">Repeat All</label>
          </div>
          <div class="flex items-center gap-3">
            <input type="checkbox" bind:checked={configForm.bluetoothEnabled} class="w-5 h-5" />
            <label class="text-sm text-gray-700">Bluetooth Enabled</label>
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Hour Format</label>
            <select bind:value={configForm.hourFormat} class="w-full px-3 py-2 border border-gray-300 rounded-lg">
              <option value={undefined}>Default</option>
              <option value={12}>12-hour</option>
              <option value={24}>24-hour</option>
            </select>
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Shutdown Timeout (s)</label>
            <input type="number" bind:value={configForm.shutdownTimeout} class="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
        </div>
        <div class="mt-6 flex gap-3">
          <button on:click={saveConfig} disabled={savingConfig} class="px-6 py-2 bg-yoto-blue text-white font-medium rounded-lg hover:bg-yoto-blue/90 disabled:opacity-50">
            {savingConfig ? "Saving..." : "Save Settings"}
          </button>
          <button on:click={refreshConfig} class="px-6 py-2 border border-gray-300 text-gray-700 font-medium rounded-lg hover:bg-gray-50">
            Refresh
          </button>
        </div>
      </div>
    {/if}

    <!-- Controls Tab -->
    {#if activeTab === "controls"}
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="bg-white rounded-xl border border-gray-200 p-6">
          <div class="flex items-center justify-between mb-4">
            <h3 class="font-semibold text-gray-900">Playback Controls</h3>
            {#if $mqttConnectedStore}
              <span class="text-xs px-2 py-1 bg-green-100 text-green-700 rounded-full">MQTT Connected</span>
            {:else}
              <button on:click={connectMQTT} class="text-xs px-2 py-1 bg-yoto-blue/10 text-yoto-blue rounded-full hover:bg-yoto-blue/20">Connect MQTT</button>
            {/if}
          </div>

          <div class="space-y-4">
            <div>
              <label class="block text-sm font-medium text-gray-700 mb-1">Play Card</label>
              <div class="flex gap-2">
                <input type="text" bind:value={cardIdToPlay} placeholder="Card ID (e.g. iYIMF)" class="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm" />
                <input type="text" bind:value={chapterKey} placeholder="Chapter" class="w-24 px-3 py-2 border border-gray-300 rounded-lg text-sm" />
              </div>
              <button on:click={() => sendCommand("play")} class="mt-2 w-full py-2 bg-yoto-green text-white font-medium rounded-lg hover:bg-yoto-green/90">▶ Play</button>
            </div>

            <div class="grid grid-cols-3 gap-2">
              <button on:click={() => sendCommand("pause")} class="py-2 bg-gray-100 text-gray-700 font-medium rounded-lg hover:bg-gray-200">⏸ Pause</button>
              <button on:click={() => sendCommand("resume")} class="py-2 bg-gray-100 text-gray-700 font-medium rounded-lg hover:bg-gray-200">▶ Resume</button>
              <button on:click={() => sendCommand("stop")} class="py-2 bg-gray-100 text-gray-700 font-medium rounded-lg hover:bg-gray-200">⏹ Stop</button>
            </div>

            <div>
              <label class="block text-sm font-medium text-gray-700 mb-1">Volume: {volumeValue}%</label>
              <input type="range" bind:value={volumeValue} min="0" max="100" class="w-full" />
              <button on:click={() => sendCommand("volume")} class="mt-2 w-full py-2 bg-yoto-blue text-white font-medium rounded-lg hover:bg-yoto-blue/90">Set Volume</button>
            </div>
          </div>
        </div>

        <div class="bg-white rounded-xl border border-gray-200 p-6">
          <h3 class="font-semibold text-gray-900 mb-4">Device Controls</h3>
          <div class="space-y-4">
            <div>
              <label class="block text-sm font-medium text-gray-700 mb-2">Ambient Light Color</label>
              <div class="flex items-center gap-3">
                <input type="color" value={`#${r.toString(16).padStart(2,"0")}${g.toString(16).padStart(2,"0")}${b.toString(16).padStart(2,"0")}`} on:input={(e) => {
                  const hex = e.currentTarget.value;
                  r = parseInt(hex.slice(1,3), 16);
                  g = parseInt(hex.slice(3,5), 16);
                  b = parseInt(hex.slice(5,7), 16);
                }} class="w-12 h-12 rounded border border-gray-300" />
                <div class="flex-1 space-y-1">
                  <div class="flex items-center gap-2"><span class="text-xs w-3">R</span><input type="range" bind:value={r} min="0" max="255" class="flex-1" /></div>
                  <div class="flex items-center gap-2"><span class="text-xs w-3">G</span><input type="range" bind:value={g} min="0" max="255" class="flex-1" /></div>
                  <div class="flex items-center gap-2"><span class="text-xs w-3">B</span><input type="range" bind:value={b} min="0" max="255" class="flex-1" /></div>
                </div>
              </div>
              <button on:click={() => sendCommand("ambients")} class="mt-3 w-full py-2 bg-yoto-orange text-white font-medium rounded-lg hover:bg-yoto-orange/90">Set Ambients</button>
            </div>

            <div class="pt-4 border-t border-gray-100">
              <button on:click={() => sendCommand("restart")} class="w-full py-2 border border-red-200 text-red-600 font-medium rounded-lg hover:bg-red-50">🔄 Restart Player</button>
            </div>

            {#if $mqttConnectedStore}
              <div class="pt-4 border-t border-gray-100">
                <button on:click={disconnectMQTT} class="w-full py-2 border border-gray-300 text-gray-700 font-medium rounded-lg hover:bg-gray-50">Disconnect MQTT</button>
              </div>
            {/if}
          </div>
        </div>
      </div>
    {/if}

    <!-- Events Tab -->
    {#if activeTab === "events"}
      <div class="bg-white rounded-xl border border-gray-200 overflow-hidden">
        <div class="p-4 border-b border-gray-200 flex items-center justify-between">
          <h3 class="font-semibold text-gray-900">MQTT Event Log</h3>
          <div class="flex items-center gap-2">
            {#if $mqttConnectedStore}
              <span class="w-2 h-2 bg-green-500 rounded-full animate-pulse"></span>
              <span class="text-xs text-gray-500">Connected</span>
            {:else}
              <button on:click={connectMQTT} class="text-xs px-3 py-1.5 bg-yoto-blue text-white rounded-lg hover:bg-yoto-blue/90">Connect</button>
            {/if}
            <button on:click={() => (mqttLog = [])} class="text-xs px-3 py-1.5 border border-gray-300 rounded-lg hover:bg-gray-50">Clear</button>
          </div>
        </div>
        <div class="h-96 overflow-auto">
          {#if mqttLog.length === 0}
            <div class="flex items-center justify-center h-full text-gray-400 text-sm">
              { $mqttConnectedStore ? "Waiting for events..." : "Connect to MQTT to see live events" }
            </div>
          {:else}
            <table class="w-full text-sm">
              <thead class="bg-gray-50 sticky top-0">
                <tr>
                  <th class="px-4 py-2 text-left text-xs font-medium text-gray-500">Time</th>
                  <th class="px-4 py-2 text-left text-xs font-medium text-gray-500">Type</th>
                  <th class="px-4 py-2 text-left text-xs font-medium text-gray-500">Data</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-100">
                {#each [...mqttLog].reverse() as entry}
                  <tr class="hover:bg-gray-50">
                    <td class="px-4 py-2 text-xs text-gray-500 whitespace-nowrap">{entry.ts.toLocaleTimeString()}</td>
                    <td class="px-4 py-2">
                      <span class="text-xs px-2 py-0.5 rounded-full {entry.type === 'event' ? 'bg-yoto-blue/10 text-yoto-blue' : entry.type === 'status' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}">{entry.type}</span>
                    </td>
                    <td class="px-4 py-2 text-xs text-gray-600 font-mono truncate max-w-xs">{JSON.stringify(entry.data)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          {/if}
        </div>
      </div>
    {/if}
  {/if}
</div>
