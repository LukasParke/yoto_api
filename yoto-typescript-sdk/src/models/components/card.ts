/**
 * Card / library models.
 */

/** Card metadata from the family library. */
export interface LibraryCard {
  cardId: string;
  card?: {
    title?: string | null;
    metadata?: {
      description?: string | null;
      author?: string | null;
      stories?: string | null;
      cover?: {
        imageL?: string | null;
        seriesorder?: number | null;
        seriestitle?: string | null;
      } | null;
    } | null;
  } | null;
}

/** Full card detail with chapter/track hierarchy. */
export interface CardDetail {
  title?: string;
  metadata?: {
    description?: string | null;
    author?: string | null;
  } | null;
  content: {
    chapters: Chapter[];
  };
}

/** A chapter within a card. */
export interface Chapter {
  key: string;
  display?: {
    icon16x16?: string | null;
  } | null;
  title?: string | null;
  duration?: number | null;
  tracks?: Track[];
}

/** A track within a chapter. */
export interface Track {
  key: string;
  display?: {
    icon16x16?: string | null;
  } | null;
  title?: string | null;
  duration?: number | null;
  format?: string | null;
  channels?: string | null;
  type?: string | null;
  trackUrl?: string | null;
}
