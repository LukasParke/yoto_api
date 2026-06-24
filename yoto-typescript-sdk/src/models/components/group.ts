/**
 * Library group models.
 */

/** A user-defined group over library cards. */
export interface CardGroup {
  id: string;
  name?: string | null;
  familyId?: string | null;
  imageId?: string | null;
  imageUrl?: string | null;
  createdAt?: string | null;
  lastModifiedAt?: string | null;
  items?: Array<{ contentId?: string; addedAt?: string | null }>;
}
