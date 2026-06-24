<script lang="ts">
  import "../app.css";
  import { tokenStore } from "$lib/stores";
  import { page } from "$app/stores";
  import { goto } from "$app/navigation";
  import { onMount } from "svelte";

  let authenticated = false;
  tokenStore.subscribe((t) => {
    authenticated = !!t;
  });

  onMount(() => {
    if (!authenticated && $page.url.pathname !== "/") {
      goto("/");
    }
  });

  const navItems = [
    { label: "Dashboard", href: "/dashboard", icon: "🏠" },
    { label: "Library", href: "/library", icon: "📚" },
  ];
</script>

<div class="flex h-screen">
  {#if authenticated}
    <aside class="w-64 bg-white border-r border-gray-200 flex flex-col">
      <div class="p-6 border-b border-gray-200">
        <h1 class="text-xl font-bold text-yoto-blue">Yoto Explorer</h1>
        <p class="text-xs text-gray-500 mt-1">API Visualizer</p>
      </div>

      <nav class="flex-1 p-4 space-y-1">
        {#each navItems as item}
          <a
            href={item.href}
            class="flex items-center gap-3 px-4 py-2.5 rounded-lg text-sm font-medium transition-colors {$page.url.pathname === item.href || $page.url.pathname.startsWith(item.href + '/') ? 'bg-yoto-blue/10 text-yoto-blue' : 'text-gray-600 hover:bg-gray-50'}"
          >
            <span>{item.icon}</span>
            {item.label}
          </a>
        {/each}
      </nav>

      <div class="p-4 border-t border-gray-200">
        <button
          on:click={() => {
            tokenStore.set(null);
            goto("/");
          }}
          class="w-full px-4 py-2 text-sm text-red-600 hover:bg-red-50 rounded-lg transition-colors"
        >
          Sign Out
        </button>
      </div>
    </aside>
  {/if}

  <main class="flex-1 overflow-auto">
    <slot />
  </main>
</div>
