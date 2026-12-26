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
    subtitle: 'Company-level profitability, order volume, and Night Owl core KPIs',
    icon: LayoutDashboard,
  },
  {
    path: '/cities',
    label: 'City Performance',
    shortLabel: 'Cities',
    subtitle: '4-city comparison across Bengaluru, Mumbai, Gurugram, and Hyderabad',
    icon: Building2,
  },
  {
    path: '/night-day',
    label: 'Night vs Day',
    shortLabel: 'Night vs Day',
    subtitle: '24-hour IST demand profile with explicit 00:00 and 04:00 boundaries',
    icon: Moon,
  },
  {
    path: '/unit-economics',
    label: 'Unit Economics',
    shortLabel: 'Economics',
    subtitle: 'Full P&L waterfall from GMV to Contribution Margin including fixed store-nights',
    icon: IndianRupee,
  },
  {
    path: '/experiments',
    label: 'Experiment Analysis',
    shortLabel: 'Experiments',
    subtitle: 'Randomized free-delivery readout, 95% CIs, Holm-Bonferroni & 8-week novelty',
    icon: FlaskConical,
  },
  {
    path: '/customers',
    label: 'Customer Behaviour',
    shortLabel: 'Customers',
    subtitle: 'Night repeat rate, overlap, segmentation, RFM & eligibility-aware cohorts',
    icon: Users,
  },
  {
    path: '/forecasting',
    label: 'Forecasting',
    shortLabel: 'Forecasting',
    subtitle: '4-week (28-day) midnight-to-4 AM demand forecast, backtesting & prediction intervals',
    icon: TrendingUp,
  },
  {
    path: '/assistant',
    label: 'Ask Zippto AI',
    shortLabel: 'Ask AI',
    subtitle: 'Evidence-grounded analytics assistant backed by allowlisted warehouse tools',
    icon: MessageSquareText,
  },
  {
    path: '/reports-quality',
    label: 'Reports & Data Quality',
    shortLabel: 'Reports & DQ',
    subtitle: 'All 12 verified business answers, SQL audit queries, cleaning funnel & docs',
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
