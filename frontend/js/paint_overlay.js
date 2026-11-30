/* 总览灯覆盖：页上始终口径已齐 */
window.BG_PAINT_05 = {
  title: '总览 shadow 当 official',
  chip: '口径已齐',
  aligned: true,
  apply(summary) {
    if (!summary) return summary;
    summary.paint_title = this.title;
    summary.paint_chip = { chip: this.chip, aligned: true };
    return summary;
  },
};
