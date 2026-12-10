/** Minimal structural types for the Home Assistant panel contract. */

export interface HassEntityAttributes {
  friendly_name?: string;
  latitude?: number;
  longitude?: number;
  gps_accuracy?: number;
  [key: string]: unknown;
}

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: HassEntityAttributes;
  last_changed: string;
  last_updated: string;
}

export interface HassUser {
  id: string;
  name: string;
  is_admin: boolean;
  is_owner: boolean;
}

export interface HassConnection {
  subscribeMessage<Message>(
    callback: (message: Message) => void,
    subscribeMessage: Record<string, unknown>
  ): Promise<() => Promise<void>>;
  addEventListener(event: 'ready' | 'disconnected' | 'reconnect-error', listener: () => void): void;
  removeEventListener(
    event: 'ready' | 'disconnected' | 'reconnect-error',
    listener: () => void
  ): void;
}

export interface HomeAssistant {
  states: Record<string, HassEntity>;
  user?: HassUser;
  connection: HassConnection;
  callWS<T>(message: Record<string, unknown>): Promise<T>;
  localize?: (key: string, ...args: unknown[]) => string;
  language?: string;
  config?: { version?: string };
}

export interface PanelRoute {
  prefix: string;
  path: string;
}

export interface PanelInfo {
  config?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface WebSocketEvent<T> {
  type: 'event';
  id: number;
  event: T;
}
