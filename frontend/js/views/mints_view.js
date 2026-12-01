const BGMintsView = {
  props: ["refreshKey"],
  data() {
    return { rows: [], error: "", filter: "" };
  },
  computed: {
    officialCount() {
      return this.rows.filter(r => r.voucher_kind === "official" && r.status === "active").length;
    },
    shadowCount() {
      return this.rows.filter(r => r.voucher_kind === "shadow").length;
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
        <h2>铸造凭证</h2>
        <p class="hint">证类分栏：正式凭证须封存见证；影子仅草案，不刷绿、不计正式账</p>
        <input class="filter" v-model="filter" placeholder="筛选关键字…" />
      </header>

      <div class="actions">
        <span class="badge official">正式凭证 {{ officialCount }}</span>
        <span class="badge shadow">影子草案 {{ shadowCount }}</span>
      </div>

      <p v-if="error" class="err">{{ error }}</p>

      <table class="data-table" v-if="filtered.length">
        <thead>
          <tr><th>ID</th><th>凭证号</th><th>锁定意图</th><th>证类</th><th>状态</th><th>金额</th><th>铸造人</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filtered" :key="r.id">
            <td>{{ r.id }}</td>
            <td class="mono">{{ r.voucher_code }}</td>
            <td>{{ r.intent_id }}</td>
            <td><span :class="['badge', r.voucher_kind]">{{ r.voucher_kind }}</span></td>
            <td><span :class="['badge', r.status === 'active' ? 'official' : 'draft']">{{ r.status }}</span></td>
            <td class="mono">{{ r.minted_amount }}</td>
            <td>{{ r.minted_by || '—' }}</td>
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
        this.rows = await BridgeAPI.list_mints();
        this.error = "";
      } catch (e) { this.error = e.message; }
    },
  },
};
