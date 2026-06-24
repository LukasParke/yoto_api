/**
 * Library operation request / response types.
 */

import type { LibraryCard } from "../components/card.js";
import type { CardDetail } from "../components/card.js";
import type { CardGroup } from "../components/group.js";

/** Request to list the card library. */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface GetCardLibraryRequest {}

/** Response from listing the card library. */
export interface GetCardLibraryResponse {
  cards: LibraryCard[];
}

/** Request to get card detail. */
export interface GetCardDetailRequest {
  /** The card ID (e.g. `iYIMF`). */
  cardId: string;
}

/** Response from getting card detail. */
export interface GetCardDetailResponse {
  card: CardDetail;
}

/** Request to list library groups. */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface GetCardGroupsRequest {}

/** Response from listing library groups. */
export interface GetCardGroupsResponse {
  groups: CardGroup[];
}
