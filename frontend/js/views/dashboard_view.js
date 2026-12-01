const BGDashboardView = {
  props: ["refreshKey"],
  data() {
    return { summary: null, error: "" };
  },
  computed: {
    cards() {
      const s = this.summary || {};
      return [
        { label: "公链", value: s.chains ?? "—" },
        { label: "跨链桥", value: s.bridges ?? "—" },
        { label: "锁定意图", value: s.lock_intents ?? "—" },
        { label: "封存见证", value: s.sealed_witnesses ?? "—" },
        // 证类分栏：正式绿栏只认 official/active。
        { label: "正式凭证（official/active）", value: s.official_vouchers ?? "—", tone: "official" },
        // 影子草案单列，仅草案展示，不刷绿、不进正式账。
        { label: "影子草案（shadow，不计正式账）", value: s.shadow_vouchers ?? "—", tone: "shadow" },
        { label: "赎回入账", value: s.posted_redeems ?? "—" },
      ];
    },
  },
  template: `
    <section class="panel bridge-panel">
      <header class="panel-head">
        <h2>运行总览</h2>
        <p class="hint">证类分栏投影：正式凭证与影子草案各列其账，禁止 shadow 绿</p>
      </header>

      <details class="help-block">
        <summary>守卫口径说明 · 中控求值配置</summary>
        <p>正式铸造凭证须先封存见证；影子铸证只作草案（shadow/draft），升正后才投影进正式绿栏。</p>
        <ul v-if="summary && summary.eval_rules">
          <li>正式栏口径：<code>{{ summary.eval_rules.official_vouchers }}</code></li>
          <li>影子栏口径：<code>{{ summary.eval_rules.shadow_vouchers }}</code></li>
          <li>影子刷绿：<b class="kind-mismatch">{{ summary.eval_rules.shadow_green_allowed ? '允许' : '禁止' }}</b></li>
        </ul>
      </details>

      <p v-if="error" class="err">{{ error }}</p>

      <div class="stat-grid">
        <div class="stat" v-for="c in cards" :key="c.label">
          <span>{{ c.label }}</span>
          <b :class="c.tone === 'shadow' ? 'badge shadow' : (c.tone === 'official' ? 'badge official' : '')">{{ c.value }}</b>
        </div>
      </div>
    </section>
  `,
  async mounted() {
    await this.load();
  },
  watch: {
    refreshKey() {
      this.load();
    },
  },
  methods: {
    async load() {
      try {
        this.summary = await BridgeAPI.dashboard();
        this.error = "";
      } catch (e) {
        this.error = e.message;
      }
    },
  },
};
