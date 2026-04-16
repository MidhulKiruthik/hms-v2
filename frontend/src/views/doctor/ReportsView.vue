<template>
  <div class="reports-page">
    <div class="page-header-gradient">
      <h1>Monthly Reports</h1>
      <p>Download your generated monthly PDF reports</p>
    </div>

    <div v-if="loading" class="loading-state">
      <div class="spinner"></div>
      <p>Loading reports...</p>
    </div>

    <div v-else class="table-card">
      <table v-if="reports.length" class="data-table desktop-only">
        <thead>
          <tr>
            <th>Filename</th>
            <th>Updated</th>
            <th>Size (KB)</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="report in reports" :key="report.filename">
            <td>{{ report.filename }}</td>
            <td>{{ formatDate(report.updated_at) }}</td>
            <td>{{ Math.ceil((report.size || 0) / 1024) }}</td>
            <td>
              <button class="btn-download" :disabled="downloading === report.filename" @click="download(report.filename)" aria-label="Download report PDF">
                {{ downloading === report.filename ? 'Downloading...' : 'Download PDF' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="reports.length" class="mobile-only mobile-cards">
        <div class="mobile-card" v-for="report in reports" :key="`mobile-${report.filename}`">
          <div class="mobile-card-row"><span class="mobile-label">File</span><span>{{ report.filename }}</span></div>
          <div class="mobile-card-row"><span class="mobile-label">Updated</span><span>{{ formatDate(report.updated_at) }}</span></div>
          <div class="mobile-card-row"><span class="mobile-label">Size</span><span>{{ Math.ceil((report.size || 0) / 1024) }} KB</span></div>
          <button class="btn-download" :disabled="downloading === report.filename" @click="download(report.filename)" aria-label="Download report PDF">
            {{ downloading === report.filename ? 'Downloading...' : 'Download PDF' }}
          </button>
        </div>
      </div>
      <div v-else class="empty-state">No data available</div>
    </div>
  </div>
</template>

<script>
import { doctorAPI } from '../../api/appointments'
import { useDialog } from '../../composables/useDialog'
import { resolveFilenameFromDisposition, triggerBrowserDownload, parseBlobError } from '../../utils/download'

export default {
  name: 'DoctorReportsView',
  setup() {
    const { showError, showSuccess } = useDialog()
    return { showError, showSuccess }
  },
  data() {
    return {
      reports: [],
      loading: false,
      downloading: ''
    }
  },
  mounted() {
    this.loadReports()
  },
  activated() {
    this.loadReports()
  },
  methods: {
    formatDate(value) {
      if (!value) return '-'
      return new Date(value).toLocaleString()
    },
    async loadReports() {
      this.loading = true
      try {
        const response = await doctorAPI.getMonthlyReports()
        this.reports = response.data.reports || []
      } catch (err) {
        this.showError(err.response?.data?.error || 'Failed to load reports')
      } finally {
        this.loading = false
      }
    },
    async download(filename) {
      this.downloading = filename
      try {
        const response = await doctorAPI.downloadMonthlyReport(filename)
        const contentDisposition = response.headers['content-disposition']
        const resolvedFilename = resolveFilenameFromDisposition(contentDisposition, filename)
        const blob = new Blob([response.data], { type: 'application/pdf' })
        triggerBrowserDownload(blob, resolvedFilename)
        this.showSuccess('Report downloaded successfully!')
      } catch (err) {
        const message = await parseBlobError(err)
        this.showError(message)
      } finally {
        this.downloading = ''
      }
    }
  }
}
</script>

<style scoped>
.reports-page { display: flex; flex-direction: column; gap: 16px; }
.page-header-gradient { background: linear-gradient(135deg, var(--color-primary), var(--color-primary-dark)); color: #fff; padding: 20px; border-radius: 12px; }
.page-header-gradient h1 { color: #fff; margin: 0 0 4px; }
.page-header-gradient p { margin: 0; opacity: 0.9; }
.table-card { background: #fff; border-radius: 12px; box-shadow: var(--shadow-base); overflow: hidden; }
.data-table { width: 100%; border-collapse: collapse; }
.data-table th, .data-table td { padding: 12px; border-bottom: 1px solid var(--color-gray-200); text-align: left; }
.loading-state, .empty-state { padding: 24px; text-align: center; }
.btn-download { padding: 8px 12px; background: var(--color-primary); color: #fff; border: none; border-radius: 8px; cursor: pointer; }
.btn-download:disabled { opacity: .6; cursor: not-allowed; }
.spinner { width: 28px; height: 28px; border: 3px solid var(--color-gray-200); border-top-color: var(--color-primary); border-radius: 50%; margin: 0 auto 8px; animation: spin .8s linear infinite; }
.desktop-only { display: table; }
.mobile-only { display: none; }
.mobile-cards { padding: 12px; display: flex; flex-direction: column; gap: 10px; }
.mobile-card { border: 1px solid var(--color-gray-200); border-radius: 10px; padding: 10px; background: var(--color-gray-50); }
.mobile-card-row { display: flex; justify-content: space-between; gap: 10px; padding: 4px 0; }
.mobile-label { color: var(--color-text-secondary); font-size: var(--font-size-xs); text-transform: uppercase; }
@media (max-width: 768px) { .desktop-only { display: none; } .mobile-only { display: block; } }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
