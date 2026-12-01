const BGReconcileView = {
  props: ["refreshKey"],
  data() {
    return { rows: [], error: "", filter: "" };
  },
  computed: {
    totalMismatch() {
      return this.rows.reduce((sum, r) => sum + (Number(r.mismatch_count) || 0), 0);
    },
    filtered() {
      if (!this.filter) return this.rows;
      const f = this.filter.toLowerCase();
      return this.rows.filter(r => JSON.stringify(r).toLowerCase().includes(f));
    },
  },
  template: `
    <section class="panel bridge-panel">
      <header class="panel-head">
        <h2>对账跑批</h2>
        <p class="hint">桥两侧账实核对：正式铸账只认 official，影子草案不并入对账基数</p>
        <input class="filter" v-model="filter" placeholder="筛选关键字…" />
      </header>

      <div class="actions">
        <span class="badge" :class="totalMismatch ? 'stub' : 'official'">累计错配 {{ totalMismatch }}</span>
      </div>

      <p v-if="error" class="err">{{ error }}</p>

      <table class="data-table" v-if="filtered.length">
        <thead>
          <tr><th>ID</th><th>跑批号</th><th>跨链桥</th><th>状态</th><th>错配数</th><th>备注</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filtered" :key="r.id">
            <td>{{ r.id }}</td>
            <td class="mono">{{ r.run_code }}</td>
            <td>{{ r.bridge_id }}</td>
            <td><span class="badge draft">{{ r.status }}</span></td>
            <td :class="Number(r.mismatch_count) ? 'kind-mismatch' : ''">{{ r.mismatch_count }}</td>
            <td>{{ r.note || '—' }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">暂无记录</p>
    </section>
  `,
  async mounted() { await this.reload(); },
  watch: { refreshKey() { this.reload(); } },
  methods: {
    async reload() {
      try {
        this.rows = await BridgeAPI.list_reconcile();
        this.error = "";
      } catch (e) { this.error = e.message; }
    },
  },
};
