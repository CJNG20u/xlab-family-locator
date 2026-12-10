import { html, type TemplateResult } from 'lit';
import { unsafeSVG } from 'lit/directives/unsafe-svg.js';
import {
  AlertOctagon,
  AlertTriangle,
  ArrowLeft,
  Battery,
  BatteryCharging,
  BatteryLow,
  Bell,
  BellOff,
  Bike,
  Briefcase,
  CalendarClock,
  Car,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Clock,
  CloudOff,
  Compass,
  Crosshair,
  Database,
  Edit3,
  Eye,
  EyeOff,
  Footprints,
  Gauge,
  GraduationCap,
  HelpCircle,
  History,
  Home,
  Info,
  ListFilter,
  LoaderCircle,
  Lock,
  Map,
  MapPin,
  MapPinned,
  Menu,
  Navigation,
  Pause,
  Phone,
  Play,
  Plus,
  Radio,
  RadioTower,
  RefreshCw,
  RotateCcw,
  Route,
  Search,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  ShieldCheck,
  ShieldOff,
  Siren,
  Smartphone,
  Timer,
  Trash2,
  TriangleAlert,
  UserMinus,
  UserPlus,
  UserRoundCheck,
  Waypoints,
  Wifi,
  WifiOff,
  X,
  type IconNode,
} from 'lucide';


export const icons = {
  AlertOctagon,
  AlertTriangle,
  ArrowLeft,
  Battery,
  BatteryCharging,
  BatteryLow,
  Bell,
  BellOff,
  Bike,
  Briefcase,
  CalendarClock,
  Car,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Clock,
  CloudOff,
  Compass,
  Crosshair,
  Database,
  Edit3,
  Eye,
  EyeOff,
  Footprints,
  Gauge,
  GraduationCap,
  HelpCircle,
  History,
  Home,
  Info,
  ListFilter,
  LoaderCircle,
  Lock,
  Map,
  MapPin,
  MapPinned,
  Menu,
  Navigation,
  Pause,
  Phone,
  Play,
  Plus,
  Radio,
  RadioTower,
  RefreshCw,
  RotateCcw,
  Route,
  Search,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  ShieldCheck,
  ShieldOff,
  Siren,
  Smartphone,
  Timer,
  Trash2,
  TriangleAlert,
  UserMinus,
  UserPlus,
  UserRoundCheck,
  Waypoints,
  Wifi,
  WifiOff,
  X,
} as const;

export type IconName = keyof typeof icons;

function escapeAttribute(value: string | number | undefined): string {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('"', '&quot;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;');
}

function nodeChildren(node: IconNode): string {
  return node
    .map(([tag, attrs]) => {
      const serialized = Object.entries(attrs)
        .map(([key, value]) => `${key}="${escapeAttribute(value)}"`)
        .join(' ');
      return `<${tag} ${serialized}></${tag}>`;
    })
    .join('');
}

export function renderIconMarkup(name: IconName, size = 16): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${nodeChildren(icons[name])}</svg>`;
}

export function icon(
  name: IconName,
  options: { size?: number; className?: string; strokeWidth?: number } = {}
): TemplateResult {
  const { size = 16, className = '', strokeWidth = 2 } = options;
  return html`<svg
    xmlns="http://www.w3.org/2000/svg"
    width=${size}
    height=${size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width=${strokeWidth}
    stroke-linecap="round"
    stroke-linejoin="round"
    class=${className}
    aria-hidden="true"
  >${unsafeSVG(nodeChildren(icons[name]))}</svg>`;
}
