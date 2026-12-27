/**
 * Named motion preset identifiers mapped to GPU-composited keyframes in index.css.
 */

export const MOTION_VARIANTS = {
  shellOpening: 'zippto-anim-fade-in',
  headerEntrance: 'zippto-anim-header-in',
  wordmarkEntrance: 'zippto-anim-wordmark',
  navItemEntrance: 'zippto-anim-nav-in',
  pageTransition: 'zippto-anim-page-enter',
  kpiEntrance: 'zippto-anim-kpi-in',
  modalBackdrop: 'zippto-anim-backdrop-in',
  modalPanel: 'zippto-anim-modal-in',
  dropdownPanel: 'zippto-anim-dropdown-in',
  chatMessage: 'zippto-anim-chat-in',
  heatmapCell: 'zippto-anim-heatmap-in',
  emptyState: 'zippto-anim-fade-up-sm',
  toastEntrance: 'zippto-anim-toast-in',
} as const;

export type MotionVariantName = keyof typeof MOTION_VARIANTS;
