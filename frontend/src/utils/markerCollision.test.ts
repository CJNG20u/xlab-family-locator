import { describe, expect, it } from 'vitest';

import { layoutLabels, type CollisionLabel, type CollisionLayout } from './markerCollision';

function overlaps(a: CollisionLayout, b: CollisionLayout): boolean {
  return (
    Math.min(a.left + a.width, b.left + b.width) > Math.max(a.left, b.left) &&
    Math.min(a.top + a.height, b.top + b.height) > Math.max(a.top, b.top)
  );
}

function labelsAtSameAnchor(count: number, anchor = { x: 200, y: 160 }): CollisionLabel[] {
  return Array.from({ length: count }, (_, index) => ({
    id: `member_${index}`,
    anchor,
    width: 86,
    height: 20,
    priority: 100 - index,
    gap: 12,
  }));
}

describe('marker collision layout', () => {
  it('repositions overlapping labels and avoids avatar obstacles', () => {
    const labels: CollisionLabel[] = [
      {
        id: 'member',
        anchor: { x: 180, y: 150 },
        width: 90,
        height: 20,
        priority: 120,
        gap: 36,
      },
      {
        id: 'place',
        anchor: { x: 180, y: 150 },
        width: 110,
        height: 22,
        priority: 60,
        gap: 36,
      },
    ];
    const layouts = layoutLabels(labels, {
      viewportWidth: 390,
      viewportHeight: 700,
      padding: 10,
      obstacles: [{ left: 156, top: 126, width: 48, height: 48 }],
    });
    expect(layouts).toHaveLength(2);
    expect(overlaps(layouts[0]!, layouts[1]!)).toBe(false);
    expect(layouts.find((item) => item.id === 'place')?.connector).not.toBeNull();
    for (const layout of layouts) {
      const distanceX = Math.max(
        layout.left - 204,
        156 - (layout.left + layout.width),
        0
      );
      const distanceY = Math.max(
        layout.top - 174,
        126 - (layout.top + layout.height),
        0
      );
      expect(Math.max(distanceX, distanceY)).toBeGreaterThanOrEqual(12);
    }
  });

  it('separates multiple members sharing the same GPS coordinate', () => {
    const layouts = layoutLabels(labelsAtSameAnchor(4), {
      viewportWidth: 390,
      viewportHeight: 700,
      padding: 10,
    });
    expect(layouts).toHaveLength(4);
    for (let first = 0; first < layouts.length; first += 1) {
      for (let second = first + 1; second < layouts.length; second += 1) {
        expect(overlaps(layouts[first]!, layouts[second]!)).toBe(false);
      }
    }
  });

  it('clamps labels into a narrow mobile viewport near screen edges', () => {
    const layouts = layoutLabels(
      [
        {
          id: 'left',
          anchor: { x: 4, y: 20 },
          width: 120,
          height: 22,
          priority: 100,
        },
        {
          id: 'right',
          anchor: { x: 316, y: 660 },
          width: 120,
          height: 22,
          priority: 100,
        },
      ],
      { viewportWidth: 320, viewportHeight: 680, padding: 10 }
    );
    for (const layout of layouts) {
      expect(layout.left).toBeGreaterThanOrEqual(10);
      expect(layout.top).toBeGreaterThanOrEqual(10);
      expect(layout.left + layout.width).toBeLessThanOrEqual(310);
      expect(layout.top + layout.height).toBeLessThanOrEqual(670);
    }
  });

  it('recalculates non-overlapping placements when zoom changes anchors', () => {
    const labels: CollisionLabel[] = [
      { id: 'a', anchor: { x: 195, y: 330 }, width: 120, height: 22, priority: 110 },
      { id: 'b', anchor: { x: 195, y: 330 }, width: 120, height: 22, priority: 100 },
    ];
    const wide = layoutLabels(labels, {
      viewportWidth: 1024,
      viewportHeight: 768,
      padding: 12,
    });
    const zoomed: CollisionLabel[] = labels.map((label) => ({
      ...label,
      anchor: { x: 95, y: 200 },
    }));
    const narrow = layoutLabels(zoomed, {
      viewportWidth: 360,
      viewportHeight: 640,
      padding: 10,
    });
    expect(overlaps(wide[0]!, wide[1]!)).toBe(false);
    expect(overlaps(narrow[0]!, narrow[1]!)).toBe(false);
    for (const layout of narrow) {
      expect(layout.left).toBeGreaterThanOrEqual(10);
      expect(layout.left + layout.width).toBeLessThanOrEqual(350);
    }
  });
});
