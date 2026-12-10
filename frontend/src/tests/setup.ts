import { vi } from 'vitest';

class ResizeObserverMock {
  static instances: ResizeObserverMock[] = [];
  disconnect = vi.fn();
  observe = vi.fn();
  unobserve = vi.fn();

  constructor() {
    ResizeObserverMock.instances.push(this);
  }
}

Object.defineProperty(globalThis, 'ResizeObserver', {
  configurable: true,
  writable: true,
  value: ResizeObserverMock,
});

Object.defineProperty(globalThis, 'matchMedia', {
  configurable: true,
  writable: true,
  value: vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
});
