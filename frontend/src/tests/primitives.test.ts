import { nothing } from 'lit';
import { describe, expect, it } from 'vitest';

import { movementBadge } from '@/components/ui/primitives';

describe('movement badge', () => {
  it('hides the prominent unknown activity label', () => {
    expect(movementBadge('unknown')).toBe(nothing);
  });

  it('renders real activity states', () => {
    expect(movementBadge('driving')).not.toBe(nothing);
    expect(movementBadge('walking')).not.toBe(nothing);
    expect(movementBadge('stationary')).not.toBe(nothing);
  });
});
