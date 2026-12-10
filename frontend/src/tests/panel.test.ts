import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('maplibre-gl', () => {
  class FakeMap {
    constructor(_options: Record<string, unknown>) {}
    addControl(): void {}
    on(): void {}
    once(): void {}
    resize(): void {}
    remove(): void {}
    getSource(): undefined {
      return undefined;
    }
    addSource(): void {}
    addLayer(): void {}
    getLayer(): undefined {
      return undefined;
    }
    flyTo(): void {}
    easeTo(): void {}
    fitBounds(): void {}
    getZoom(): number {
      return 12;
    }
    getStyle(): { layers: unknown[] } {
      return { layers: [] };
    }
    setPaintProperty(): void {}
  }
  class FakeMarker {
    constructor(_options: { element: HTMLElement }) {}
    setLngLat(): this {
      return this;
    }
    addTo(): this {
      return this;
    }
    remove(): void {}
  }
  return {
    Map: FakeMap,
    Marker: FakeMarker,
    LngLatBounds: class {
      extend(): void {}
      getCenter(): [number, number] {
        return [0, 0];
      }
    },
    NavigationControl: class {},
    AttributionControl: class { constructor(_options?: unknown) {} },
    setWorkerUrl: vi.fn(),
  };
});

import { MockFamilyLocatorAdapter } from '@/dev/mockAdapter';
import { XlabFamilyLocatorPanel } from '@/panel';

function text(panel: XlabFamilyLocatorPanel): string {
  return panel.shadowRoot?.textContent ?? '';
}

describe('xlab-family-locator-panel', () => {
  let panel!: XlabFamilyLocatorPanel;

  afterEach(() => {
    panel?.remove();
    document.body.innerHTML = '';
  });

  async function mount(): Promise<XlabFamilyLocatorPanel> {
    const element = new XlabFamilyLocatorPanel();
    element.adapter = new MockFamilyLocatorAdapter();
    document.body.append(element);
    await vi.waitFor(() => expect(element.snapshot).not.toBeNull());
    await element.updateComplete;
    return element;
  }

  it('renders the preserved desktop and mobile navigation', async () => {
    panel = await mount();
    const root = panel.shadowRoot!;
    expect(root.querySelectorAll('header nav button')).toHaveLength(7);
    expect(root.querySelectorAll('nav[aria-label="Mobile navigation"] button')).toHaveLength(5);
    expect(root.querySelector('nav[aria-label="Mobile navigation"]')?.className).toContain(
      'xlab-mobile-nav'
    );
    expect(text(panel)).toContain('Family Overview');
    expect(text(panel)).toContain('xLab Family Locator');
    expect(text(panel)).toContain('Testville, Test State, Testland');
    expect(text(panel)).toContain('1 Demo Street');
  });

  it('shows the Home Assistant sidebar button in narrow mode', async () => {
    panel = await mount();
    panel.narrow = true;
    await panel.updateComplete;
    expect(
      panel.shadowRoot!.querySelector('button[aria-label="Open Home Assistant sidebar"]')
    ).not.toBeNull();
  });

  it('renders real trip history while keeping unfinished screens planned', async () => {
    panel = await mount();
    panel.navigate('trips');
    await vi.waitFor(() => expect(text(panel)).toContain('Ongoing'));
    expect(text(panel)).toContain('Trip History');
    expect(text(panel)).toContain('Demo Depot');
    expect(text(panel)).toContain('Recorded');

    panel.navigate('alerts');
    await vi.waitFor(() => expect(text(panel)).toContain('Demo arrival home'));
    expect(text(panel)).toContain('Smart Alerts');
    expect(text(panel)).toContain('Alert rules');

    panel.navigate('safety');
    await vi.waitFor(() => expect(text(panel)).toContain('Safety Center'));
    expect(text(panel)).toContain('not a certified emergency response system');
    expect(text(panel)).toContain('Enable Safety Center');

    panel.navigate('places');
    await panel.updateComplete;
    expect(text(panel)).toContain('Saved Places');
    expect(text(panel)).toContain('Demo School');
    expect(text(panel)).toContain('HA zone');
  });

  it('states privacy limits without claiming end-to-end encryption', async () => {
    panel = await mount();
    panel.navigate('settings');
    await panel.updateComplete;
    const content = text(panel).toLowerCase();
    expect(content).toContain('privacy & security boundaries');
    expect(content).toContain('not end-to-end encrypted');
    expect(content).toContain('does not disable the companion app');
    expect(content).toContain('home assistant administrators can read');
    expect(content).not.toContain('e2ee');
    expect(content).toContain('sharing on');
    expect(content).toContain('map sensors');
    expect(content).toContain('ha default');
    expect(content).toContain('enable dark (network)');
    expect(content).toContain('openfreemap');
  });

  it('selects a native Companion device and auto-fills its sensors', async () => {
    panel = await mount();
    panel.navigate('settings');
    await panel.updateComplete;
    const addButton = [...panel.shadowRoot!.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Add Member')
    );
    expect(addButton).toBeTruthy();
    addButton!.click();
    await vi.waitFor(() => expect(panel.addMemberDiscovery).not.toBeNull());
    await panel.updateComplete;

    const tablet = [...panel.shadowRoot!.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Demo Tablet')
    );
    expect(tablet).toBeTruthy();
    tablet!.click();
    await panel.updateComplete;

    expect(panel.addDeviceId).toBe('demo_device_3');
    expect(panel.addTracker).toBe('device_tracker.demo_tablet');
    expect(panel.addBattery).toBe('sensor.demo_tablet_battery_level');
    expect(panel.addAddress).toBe('sensor.demo_tablet_geocoded_location');
    expect(panel.addPlatform).toBe('ios');
  });

  it('enables OpenFreeMap only after an explicit button action', async () => {
    panel = await mount();
    panel.navigate('settings');
    await panel.updateComplete;
    const darkMap = [...panel.shadowRoot!.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Enable Dark (network)')
    );
    expect(darkMap).toBeTruthy();
    darkMap!.click();
    await vi.waitFor(() => expect(panel.snapshot?.settings.mapSource).toBe('openfreemap_dark'));
    await panel.updateComplete;
    expect(text(panel)).toContain('Network tiles allowed');
  });

  it('rate-limits the Request Location Update action in the UI', async () => {
    panel = await mount();
    await panel.requestLocationUpdate('demo_member_1');
    expect(panel.requestCooldownRemaining('demo_member_1')).toBeGreaterThan(0);
    expect(text(panel)).toContain('Location update requested');
  });
it('shows privacy-safe tracking diagnostics for an enrolled device', async () => {
    panel = await mount();
    panel.navigate('settings');
    await panel.updateComplete;
    const button = [...panel.shadowRoot!.querySelectorAll('button')].find((item) =>
      item.textContent?.includes('Check device')
    );
    expect(button).toBeTruthy();
    button!.click();
    await vi.waitFor(() => expect(text(panel)).toContain('Updates last hour'));
    expect(text(panel)).toContain('14 accepted');
    expect(text(panel)).toContain('Recorder');
    expect(text(panel)).toContain('low accuracy');
  });

  it('selects a historical trip and sends its route to the map', async () => {
    panel = await mount();
    panel.navigate('trips');
    await vi.waitFor(() => expect(text(panel)).toContain('Demo Office'));
    const map = panel.shadowRoot!.querySelector('xlab-locator-map') as HTMLElement & {
      trips: Array<{ id: string }>;
    };
    const before = panel.tripsFocusNonce;
    panel.selectTrip('trip_demo_completed');
    await panel.updateComplete;
    expect(map.trips[0]?.id).toBe('trip_demo_completed');
    expect(panel.tripsFocusNonce).toBeGreaterThan(before);
  });

  it('opens the alert editor and tests notifications', async () => {
    panel = await mount();
    panel.navigate('alerts');
    await vi.waitFor(() => expect(text(panel)).toContain('Demo arrival home'));
    const testButton = [...panel.shadowRoot!.querySelectorAll('button')].find((item) =>
      item.textContent?.includes('Test')
    );
    testButton!.click();
    await vi.waitFor(() => expect(text(panel)).toContain('Test notification sent to service'));
    const newButton = [...panel.shadowRoot!.querySelectorAll('button')].find((item) =>
      item.textContent?.includes('New Alert')
    );
    newButton!.click();
    await panel.updateComplete;
    expect(text(panel)).toContain('Create alert');
    expect(text(panel)).toContain('Notification recipients');
  });

  it('opens the custom place editor with map picking enabled', async () => {
    panel = await mount();
    panel.navigate('places');
    await panel.updateComplete;
    const addButton = [...panel.shadowRoot!.querySelectorAll('button')].find((item) =>
      item.textContent?.includes('Add Place')
    );
    addButton!.click();
    await panel.updateComplete;
    expect(text(panel)).toContain('New custom place');
    expect(text(panel)).toContain('Tap the map to place the pin');
    const map = panel.shadowRoot!.querySelector('xlab-locator-map') as HTMLElement & {
      pickLocationMode: boolean;
    };
    expect(map.pickLocationMode).toBe(true);
  });
});
