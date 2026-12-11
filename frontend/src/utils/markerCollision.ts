/**
 * Screen-space collision management for DOM map markers.
 *
 * Geographic anchors are never modified. Labels are repositioned around their
 * anchor with connector lines back to the true location.
 */

export type LabelPlacement =
  | 'top'
  | 'bottom'
  | 'left'
  | 'right'
  | 'top-left'
  | 'top-right'
  | 'bottom-left'
  | 'bottom-right';

export interface CollisionPoint {
  x: number;
  y: number;
}

export interface CollisionRect {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface CollisionLabel {
  id: string;
  anchor: CollisionPoint;
  width: number;
  height: number;
  priority?: number;
  gap?: number;
  placements?: LabelPlacement[];
  connector?: boolean;
}

export interface CollisionLayout {
  id: string;
  left: number;
  top: number;
  width: number;
  height: number;
  placement: LabelPlacement;
  connector: {
    start: CollisionPoint;
    end: CollisionPoint;
  } | null;
}

export interface CollisionOptions {
  viewportWidth: number;
  viewportHeight: number;
  padding?: number;
  obstacles?: CollisionRect[];
  labelGap?: number;
}

const DEFAULT_PLACEMENTS: LabelPlacement[] = [
  'top',
  'bottom',
  'right',
  'left',
  'top-right',
  'top-left',
  'bottom-right',
  'bottom-left',
];

export function layoutLabels(
  labels: CollisionLabel[],
  options: CollisionOptions
): CollisionLayout[] {
  const padding = options.padding ?? 8;
  const defaultGap = options.labelGap ?? 12;
  const obstacles = (options.obstacles ?? []).map((rect) => inflate(rect, 4));
  const placed: CollisionRect[] = [];
  const result: CollisionLayout[] = [];

  const ordered = [...labels].sort(
    (a, b) => (b.priority ?? 0) - (a.priority ?? 0)
  );

  for (const label of ordered) {
    const placements = label.placements ?? DEFAULT_PLACEMENTS;
    const gap = label.gap ?? defaultGap;
    let best: { placement: LabelPlacement; rect: CollisionRect; score: number } | null =
      null;

    for (const placement of placements) {
      const raw = rectForPlacement(label, placement, gap);
      const clamped = clampRect(
        raw,
        options.viewportWidth,
        options.viewportHeight,
        padding
      );
      const outside = overflowArea(
        raw,
        options.viewportWidth,
        options.viewportHeight,
        padding
      );
      let score = outside * 1000;
      for (const obstacle of obstacles) score += overlapArea(clamped, obstacle);
      for (const rect of placed) score += overlapArea(clamped, inflate(rect, 4));
      // Prefer placements that require the least edge clamping.
      score += (Math.abs(clamped.left - raw.left) + Math.abs(clamped.top - raw.top)) * 2;
      if (!best || score < best.score) best = { placement, rect: clamped, score };
      if (score === 0) break;
    }

    if (!best) continue;
    placed.push(best.rect);
    const shouldConnect = label.connector !== false;
    const end = nearestPointOnRect(label.anchor, best.rect);
    const distance = Math.hypot(end.x - label.anchor.x, end.y - label.anchor.y);
    result.push({
      id: label.id,
      left: best.rect.left,
      top: best.rect.top,
      width: best.rect.width,
      height: best.rect.height,
      placement: best.placement,
      connector:
        shouldConnect && distance > 2
          ? { start: { ...label.anchor }, end }
          : null,
    });
  }

  return result;
}

function rectForPlacement(
  label: CollisionLabel,
  placement: LabelPlacement,
  gap: number
): CollisionRect {
  const { x, y } = label.anchor;
  const { width, height } = label;
  switch (placement) {
    case 'top':
      return { left: x - width / 2, top: y - gap - height, width, height };
    case 'bottom':
      return { left: x - width / 2, top: y + gap, width, height };
    case 'right':
      return { left: x + gap, top: y - height / 2, width, height };
    case 'left':
      return { left: x - gap - width, top: y - height / 2, width, height };
    case 'top-left':
      return { left: x - gap - width, top: y - gap - height, width, height };
    case 'top-right':
      return { left: x + gap, top: y - gap - height, width, height };
    case 'bottom-left':
      return { left: x - gap - width, top: y + gap, width, height };
    case 'bottom-right':
      return { left: x + gap, top: y + gap, width, height };
  }
}

function clampRect(
  rect: CollisionRect,
  viewportWidth: number,
  viewportHeight: number,
  padding: number
): CollisionRect {
  const maxLeft = Math.max(padding, viewportWidth - padding - rect.width);
  const maxTop = Math.max(padding, viewportHeight - padding - rect.height);
  return {
    ...rect,
    left: Math.min(Math.max(rect.left, padding), maxLeft),
    top: Math.min(Math.max(rect.top, padding), maxTop),
  };
}

function overflowArea(
  rect: CollisionRect,
  viewportWidth: number,
  viewportHeight: number,
  padding: number
): number {
  const left = Math.max(0, padding - rect.left);
  const top = Math.max(0, padding - rect.top);
  const right = Math.max(0, rect.left + rect.width - (viewportWidth - padding));
  const bottom = Math.max(0, rect.top + rect.height - (viewportHeight - padding));
  return left + top + right + bottom;
}

function overlapArea(a: CollisionRect, b: CollisionRect): number {
  const width = Math.min(a.left + a.width, b.left + b.width) - Math.max(a.left, b.left);
  const height = Math.min(a.top + a.height, b.top + b.height) - Math.max(a.top, b.top);
  return width > 0 && height > 0 ? width * height : 0;
}

function inflate(rect: CollisionRect, amount: number): CollisionRect {
  return {
    left: rect.left - amount,
    top: rect.top - amount,
    width: rect.width + amount * 2,
    height: rect.height + amount * 2,
  };
}

function nearestPointOnRect(
  point: CollisionPoint,
  rect: CollisionRect
): CollisionPoint {
  return {
    x: Math.min(Math.max(point.x, rect.left), rect.left + rect.width),
    y: Math.min(Math.max(point.y, rect.top), rect.top + rect.height),
  };
}
