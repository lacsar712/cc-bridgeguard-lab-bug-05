const BGStubsView = {
  props: ["refreshKey"],
  data() {
    return { rows: [], error: "", note: "", filter: "" };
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
        <h2>空桩模块</h2>
        <p class="hint">终局性预言机桥 / 合规筛查桥为空桩，探测须返回 501，不参与铸赎正式账</p>
        <input class="filter" v-model="filter" placeholder="筛选关键字…" />
      </header>

      <p v-if="error" class="err">{{ error }}</p>
      <p v-if="note" class="hint">{{ note }}</p>

      <div class="stub-grid" v-if="filtered.length">
        <div class="stat" v-for="s in filtered" :key="s.key">
          <span>{{ s.title }}</span>
          <b><span class="badge stub">{{ s.status }}</span></b>
          <div class="actions">
            <button @click="ping(s.key)">探测空桩</button>
          </div>
        </div>
      </div>
      <p v-else class="hint">暂无空桩</p>
    </section>
  `,
  async mounted() { await this.load(); },
  watch: { refreshKey() { this.load(); } },
  methods: {
    async load() {
      try {
        this.rows = await BridgeAPI.stubs();
        this.error = "";
      } catch (e) { this.error = e.message; }
    },
    async ping(key) {
      try {
        await BridgeAPI.callStub(key);
        this.note = "意外成功（空桩应返回 501）";
      } catch (e) {
        this.note = key + " 探测结果：HTTP " + e.status + "（空桩未实现，符合预期）";
      }
    },
  },
};
