const BGIntentsView = {
  props: ["refreshKey"],
  data() {
    return { rows: [], error: "", filter: "" };
  },
  computed: {
    filtered() {
      if (!this.filter) return this.rows;
      const f = this.filter.toLowerCase();
      return this.rows.filter(r => JSON.stringify(r).toLowerCase().includes(f));
    },
  },
  template: `
    <section class="panel bridge-panel">
      <header class="panel-head">
        <h2>锁定意图</h2>
        <p class="hint">原链锁定意图登记：draft 锁定后才可封存见证、走正式铸造；影子草案不计正式账</p>
        <input class="filter" v-model="filter" placeholder="筛选关键字…" />
      </header>

      <p v-if="error" class="err">{{ error }}</p>

      <table class="data-table" v-if="filtered.length">
        <thead>
          <tr><th>ID</th><th>意图号</th><th>跨链桥</th><th>资产/金额</th><th>状态</th><th>存证接收方</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filtered" :key="r.id">
            <td>{{ r.id }}</td>
            <td class="mono">{{ r.intent_code }}</td>
            <td>{{ r.bridge_title || r.bridge_id }}</td>
            <td class="mono">{{ r.asset_symbol }} {{ r.amount_wei }}</td>
            <td><span :class="['badge', r.status === 'draft' ? 'draft' : 'official']">{{ r.status }}</span></td>
            <td class="mono">{{ r.dst_recipient || '—' }}</td>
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
        this.rows = await BridgeAPI.list_intents();
        this.error = "";
      } catch (e) { this.error = e.message; }
    },
  },
};
