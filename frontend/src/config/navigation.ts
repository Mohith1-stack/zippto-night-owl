import {
  LayoutDashboard,
  Building2,
  Moon,
  IndianRupee,
  FlaskConical,
  Users,
  TrendingUp,
  MessageSquareText,
  FileCheck2,
  type LucideIcon,
} from 'lucide-react';

export interface NavItem {
  path: string;
  label: string;
  shortLabel: string;
  subtitle: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  {
    path: '/',
    label: 'Executive Overview',
    shortLabel: 'Overview',
    subtitle: 'Business performance, order volume, and contribution margin',
    icon: LayoutDashboard,
  },
  {
    path: '/cities',
    label: 'City Performance',
    shortLabel: 'Cities',
    subtitle: 'Order volume, net GMV, and night profitability across four cities',
    icon: Building2,
  },
  {
    path: '/night-day',
    label: 'Night vs Day',
    shortLabel: 'Night vs Day',
    subtitle: '24-hour IST demand profile across night (00:00–03:59) and day (04:00–23:59)',
    icon: Moon,
  },
  {
    path: '/unit-economics',
    label: 'Unit Economics',
    shortLabel: 'Economics',
    subtitle: 'Merchandise margin, discounts, rider, packaging, and fixed store costs',
    icon: IndianRupee,
  },
  {
    path: '/experiments',
    label: 'Experiment Analysis',
    shortLabel: 'Experiments',
    subtitle: 'Free-delivery test outcomes, confidence intervals, and 8-week trend',
    icon: FlaskConical,
  },
  {
    path: '/customers',
    label: 'Customer Behaviour',
    shortLabel: 'Customers',
    subtitle: 'Night repeat rates, daytime overlap, segments, and cohort retention',
    icon: Users,
  },
  {
    path: '/forecasting',
    label: 'Forecasting',
    shortLabel: 'Forecasting',
    subtitle: 'Historical 28-day night demand projection as of cutoff 2026-11-22',
    icon: TrendingUp,
  },
  {
    path: '/assistant',
    label: 'Ask Zippto',
    shortLabel: 'Ask Zippto',
    subtitle: 'Ask questions about orders, profitability, and customers',
    icon: MessageSquareText,
  },
  {
    path: '/reports-quality',
    label: 'Reports & Data Quality',
    shortLabel: 'Reports & DQ',
    subtitle: 'Verified business answers, SQL definitions, and data-quality records',
    icon: FileCheck2,
  },
];

export const CHART_COLORS = {
  accent: '#8B7CFF',
  accentMuted: '#6D5DF6',
  positive: '#22C55E',
  negative: '#F87171',
  warning: '#FBBF24',
  slate: '#94A3B8',
  cyan: '#38BDF8',
  grid: '#1E293B',
  axis: '#64748B',
  tooltipBg: '#0B1220',
  tooltipBorder: '#243149',
} as const;

export const HOUR_BAND_OPTIONS: string[] = [
  '00:00-00:59 (Night)',
  '01:00-01:59 (Night)',
  '02:00-02:59 (Night)',
  '03:00-03:59 (Night)',
  '04:00-05:59 (Off-Hours)',
  '06:00-09:59 (Morning)',
  '10:00-16:59 (Midday)',
  '17:00-21:59 (Evening Peak)',
  '22:00-23:59 (Late Evening)',
];
