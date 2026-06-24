<script lang="ts">
  import { onMount } from "svelte";
  import { goto } from "$app/navigation";
  import { tokenStore, libraryStore, groupsStore } from "$lib/stores";
  import { createSDK } from "$lib/yoto";
  import type { CardDetail } from "yoto-sdk";

  let loading = true;
  let error = "";
  let search = "";
  let selectedGroup: string | null = null;
  let selectedCard: { cardId: string; detail: CardDetail } | null = null;

  onMount(async () => {
    const token = $tokenStore;
    if (!token) {
      goto("/");
      return;
    }

    try {
      const sdk = createSDK(token.accessToken);
      const [{ cards }, { groups }] = await Promise.all([
        sdk.library.getCards(),
        sdk.library.getGroups(),
      ]);
      libraryStore.set(cards);
      groupsStore.set(groups);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  });

  async function openCard(cardId: string) {
    const token = $tokenStore;
    if (!token) return;
    try {
      const sdk = createSDK(token.accessToken);
      const { card } = await sdk.library.getCardDetail({ cardId });
      selectedCard = { cardId, detail: card };
    } catch (e) {
      alert("Failed to load card detail: " + (e instanceof Error ? e.message : String(e)));
    }
  }

  $: filteredCards = $libraryStore.filter((card) => {
    const matchesSearch = !search ||
      card.card?.title?.toLowerCase().includes(search.toLowerCase()) ||
      card.card?.metadata?.author?.toLowerCase().includes(search.toLowerCase());
    const matchesGroup = !selectedGroup ||
      $groupsStore.find((g) => g.id === selectedGroup)?.items?.some((i) => i.contentId === card.cardId);
    return matchesSearch && matchesGroup;
  });
</script>

<div class="p-8">
  <div class="mb-8">
    <h2 class="text-2xl font-bold text-gray-900">Library</h2>
    <p class="text-gray-500 mt-1">{filteredCards.length} cards</p>
  </div>

  <div class="flex flex-col sm:flex-row gap-4 mb-6">
    <input
      type="text"
      bind:value={search}
      placeholder="Search cards..."
      class="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-yoto-blue focus:border-yoto-blue outline-none"
    />
    <select
      bind:value={selectedGroup}
      class="px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-yoto-blue outline-none bg-white"
    >
      <option value={null}>All groups</option>
      {#each $groupsStore as group}
        <option value={group.id}>{group.name}</option>
      {/each}
    </select>
  </div>

  {#if loading}
    <div class="flex items-center justify-center h-64">
      <div class="w-8 h-8 border-2 border-yoto-blue border-t-transparent rounded-full animate-spin"></div>
    </div>
  {:else if error}
    <div class="p-4 bg-red-50 text-red-700 rounded-lg">{error}</div>
  {:else}
    <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
      {#each filteredCards as card}
        <button
          on:click={() => openCard(card.cardId)}
          class="text-left bg-white rounded-xl border border-gray-200 overflow-hidden hover:shadow-md hover:border-yoto-blue/30 transition-all"
        >
          {#if card.card?.metadata?.cover?.imageL}
            <div class="aspect-square bg-gray-100">
              <img
                src={card.card.metadata.cover.imageL}
                alt={card.card?.title ?? ""}
                class="w-full h-full object-cover"
                loading="lazy"
              />
            </div>
          {:else}
            <div class="aspect-square bg-gray-100 flex items-center justify-center">
              <span class="text-4xl">🎵</span>
            </div>
          {/if}
          <div class="p-3">
            <h4 class="font-medium text-sm text-gray-900 line-clamp-2">{card.card?.title ?? card.cardId}</h4>
            <p class="text-xs text-gray-500 mt-1 truncate">{card.card?.metadata?.author ?? "Unknown author"}</p>
          </div>
        </button>
      {/each}
    </div>
  {/if}
</div>

{#if selectedCard}
  <div class="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50" on:click={() => (selectedCard = null)}>
    <div class="bg-white rounded-2xl max-w-lg w-full max-h-[80vh] overflow-auto shadow-xl" on:click|stopPropagation>
      <div class="p-6">
        <div class="flex justify-between items-start mb-4">
          <h3 class="text-xl font-bold">{selectedCard.detail.title ?? selectedCard.cardId}</h3>
          <button on:click={() => (selectedCard = null)} class="text-gray-400 hover:text-gray-600 text-2xl">&times;</button>
        </div>

        {#if selectedCard.detail.metadata?.description}
          <p class="text-gray-600 text-sm mb-4">{selectedCard.detail.metadata.description}</p>
        {/if}

        {#if selectedCard.detail.metadata?.author}
          <p class="text-sm text-gray-500 mb-4">By {selectedCard.detail.metadata.author}</p>
        {/if}

        <div class="space-y-3">
          <h4 class="font-semibold text-sm text-gray-700">Chapters</h4>
          {#each selectedCard.detail.content.chapters as chapter}
            <div class="border border-gray-100 rounded-lg p-3">
              <div class="flex items-center gap-2">
                {#if chapter.display?.icon16x16}
                  <img src={chapter.display.icon16x16} alt="" class="w-6 h-6 rounded" />
                {/if}
                <span class="font-medium text-sm">{chapter.title ?? chapter.key}</span>
              </div>
              {#if chapter.tracks?.length}
                <div class="mt-2 pl-8 space-y-1">
                  {#each chapter.tracks as track}
                    <div class="text-xs text-gray-500 flex justify-between">
                      <span>{track.title ?? track.key}</span>
                      {#if track.duration}
                        <span>{Math.floor(track.duration / 60)}:{String(track.duration % 60).padStart(2, "0")}</span>
                      {/if}
                    </div>
                  {/each}
                </div>
              {/if}
            </div>
          {/each}
        </div>
      </div>
    </div>
  </div>
{/if}
