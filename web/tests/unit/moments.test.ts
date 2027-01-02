// ut_groupMoments: photos by day and moment for the album grid (spec-122 R7).
import { describe, expect, it } from "vitest";

import { dayLabel, gridOrder, groupMoments, takenLabel } from "@/lib/moments";
import type { Photo } from "@/lib/types";

function photo(id: string, scene: number | null, takenAt: string | null): Photo {
  return { photo_id: id, rank: 1, picked: true, reason: "r", scene, taken_at: takenAt, display_url: null, view_url: null };
}

describe("groupMoments", () => {
  const photos = [
    photo("late", 5, "2025-08-24T15:45:23"),
    photo("solo", null, "2025-08-22T19:40:44"),
    photo("early-b", 1, null),
    photo("early-a", 1, "2025-08-22T12:36:04"),
    photo("undated", 9, null),
    photo("undated-solo", null, null),
  ];
  const days = groupMoments(photos);

  it("orders days by date and puts moments with no date at all last", () => {
    expect(days.map((d) => d.day)).toEqual(["2025-08-22", "2025-08-24", null]);
  });

  it("keeps a scene together, dated photos first, and places it by its first dated photo", () => {
    const first = days[0].moments[0];
    expect(first.scene).toBe(1);
    expect(first.time).toBe("12:36");
    expect(first.photos.map((p) => p.photo_id)).toEqual(["early-a", "early-b"]);
  });

  it("a photo with no scene stands on its own", () => {
    expect(days[0].moments[1].photos.map((p) => p.photo_id)).toEqual(["solo"]);
    expect(days[0].moments[1].scene).toBeNull();
  });

  it("walks the photos in grid order for the photo view", () => {
    expect(gridOrder(days).map((p) => p.photo_id)).toEqual(["early-a", "early-b", "solo", "late", "undated", "undated-solo"]);
  });
});

describe("labels", () => {
  it("reads the camera's local time as written", () => {
    expect(dayLabel("2025-08-22")).toBe("Friday 22 August 2025");
    expect(takenLabel("2025-08-24T15:45:23")).toBe("Sun 24 Aug 2025, 15:45");
    expect(takenLabel(null)).toBeNull();
  });
});
