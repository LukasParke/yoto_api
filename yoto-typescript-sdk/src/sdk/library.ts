/**
 * Library resource — cards and groups.
 */

import type { BaseClient } from "../lib/base.js";
import type {
  GetCardLibraryRequest,
  GetCardLibraryResponse,
  GetCardDetailRequest,
  GetCardDetailResponse,
  GetCardGroupsRequest,
  GetCardGroupsResponse,
} from "../models/operations/library.js";
import type { LibraryCard, CardDetail } from "../models/components/card.js";
import type { CardGroup } from "../models/components/group.js";

export class Library {
  constructor(private readonly client: BaseClient) {}

  /**
   * Get metadata for all cards in the family's library.
   *
   * @param request - Empty request object (reserved for future pagination).
   * @returns The card library.
   */
  async getCards(
    _request: GetCardLibraryRequest = {}
  ): Promise<GetCardLibraryResponse> {
    const res = await this.client.request<{ cards: LibraryCard[] }>({
      operationID: "getCardLibrary",
      method: "GET",
      path: "/card/family/library",
    });
    return { cards: res.data.cards ?? [] };
  }

  /**
   * Get full card detail including chapter and track hierarchy.
   *
   * @param request - Must include `cardId`.
   * @returns The card detail.
   */
  async getCardDetail(
    request: GetCardDetailRequest
  ): Promise<GetCardDetailResponse> {
    const res = await this.client.request<{ card: CardDetail }>({
      operationID: "getCardDetail",
      method: "GET",
      path: `/card/${encodeURIComponent(request.cardId)}`,
    });
    return { card: res.data.card };
  }

  /**
   * Get user-defined groups over library cards.
   *
   * @param request - Empty request object.
   * @returns The list of groups.
   */
  async getGroups(
    _request: GetCardGroupsRequest = {}
  ): Promise<GetCardGroupsResponse> {
    const res = await this.client.request<CardGroup[]>({
      operationID: "getCardGroups",
      method: "GET",
      path: "/card/family/library/groups",
    });
    return { groups: Array.isArray(res.data) ? res.data : [] };
  }
}
