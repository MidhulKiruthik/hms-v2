<template>
  <div class="dashboard">
    <!-- Page Header with Search -->
    <div class="dashboard-header">
      <div class="header-content">
        <h1>Dashboard</h1>
        <p>System overview - Last updated: {{ lastUpdated }}</p>
      </div>
      <div class="global-search">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="11" cy="11" r="8"></circle>
          <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
        </svg>
        <input 
          v-model="globalSearchQuery" 
          @input="handleGlobalSearch" 
          type="text" 
          placeholder="Quick search..." 
          class="search-input"
        />
        <button v-if="globalSearchQuery" @click="clearGlobalSearch" class="search-clear">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"></line>
            <line x1="6" y1="6" x2="18" y2="18"></line>
          </svg>
        </button>
      </div>
    </div>

    <!-- Global Search Results (if visible) -->
    <div v-if="globalSearchResults && globalSearchQuery" class="search-results-card">
      <div class="search-results-header">
        <h3>Search Results for "{{ globalSearchQuery }}"</h3>
        <button @click="clearGlobalSearch" class="close-results">✕</button>
      </div>
      <div v-if="globalSearchResults.doctors?.length > 0" class="search-section">
        <h4>Doctors ({{ globalSearchResults.doctors.length }})</h4>
        <div class="search-items">
          <router-link v-for="doc in globalSearchResults.doctors" :key="'doc-' + doc.id" :to="'/admin/doctors'" class="search-item">
            <span class="item-name">{{ doc.name }}</span>
            <span class="item-meta">{{ doc.specialization }}</span>
          </router-link>
        </div>
      </div>
      <div v-if="globalSearchResults.patients?.length > 0" class="search-section">
        <h4>Patients ({{ globalSearchResults.patients.length }})</h4>
        <div class="search-items">
          <router-link v-for="patient in globalSearchResults.patients" :key="'patient-' + patient.id" :to="'/admin/patients'" class="search-item">
            <span class="item-name">{{ patient.name }}</span>
            <span class="item-meta">{{ patient.email }}</span>
          </router-link>
        </div>
      </div>
      <div v-if="!globalSearchResults.doctors?.length && !globalSearchResults.patients?.length" class="no-results">
        <p>No results found</p>
      </div>
    </div>

    <!-- Error State -->
    <div v-if="error" class="alert alert-danger">
      {{ error }}
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="loading-state">
      <div class="spinner"></div>
      <p>Loading dashboard...</p>
    </div>

    <!-- Main Content (only when not loading) -->
    <template v-if="!loading">
      <!-- KEY METRICS ROW - Primary KPIs (visible without scroll) -->
      <div class="key-metrics">
        <div class="metric-card metric-card--large metric-card--primary">
          <div class="metric-header">
            <span class="metric-label">Today's Appointments</span>
            <svg aria-hidden="true" class="metric-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
              <line x1="16" y1="2" x2="16" y2="6"></line>
              <line x1="8" y1="2" x2="8" y2="6"></line>
            </svg>
          </div>
          <div class="metric-value">{{ stats.todayAppointments || 0 }}</div>
          <div class="metric-trend">Scheduled for today</div>
        </div>

        <div class="metric-card metric-card--large metric-card--warning">
          <div class="metric-header">
            <span class="metric-label">Pending Appointments</span>
            <svg aria-hidden="true" class="metric-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"></circle>
              <polyline points="12 6 12 12 16 14"></polyline>
            </svg>
          </div>
          <div class="metric-value">{{ stats.pendingAppointments || 0 }}</div>
          <div class="metric-trend">Awaiting confirmation</div>
        </div>

        <div class="metric-card metric-card--large metric-card--success">
          <div class="metric-header">
            <span class="metric-label">New Patients (Month)</span>
            <svg aria-hidden="true" class="metric-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
              <circle cx="9" cy="7" r="4"></circle>
              <path d="M23 21v-2a4 4 0 0 0-3-3.87"></path>
              <path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
            </svg>
          </div>
          <div class="metric-value">{{ stats.newPatients || 0 }}</div>
          <div class="metric-trend">This month</div>
        </div>

        <div class="metric-card metric-card--large metric-card--info">
          <div class="metric-header">
            <span class="metric-label">Total Patients</span>
            <svg aria-hidden="true" class="metric-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
              <circle cx="9" cy="7" r="4"></circle>
            </svg>
          </div>
          <div class="metric-value">{{ stats.patients || 0 }}</div>
          <div class="metric-trend">Registered</div>
        </div>
      </div>

      <!-- SECONDARY METRICS ROW - Summary stats -->
      <div class="secondary-metrics">
        <div class="metric-card metric-card--small">
          <span class="metric-label">Total Doctors</span>
          <div class="metric-value">{{ stats.doctors || 0 }}</div>
        </div>
        <div class="metric-card metric-card--small">
          <span class="metric-label">Departments</span>
          <div class="metric-value">{{ stats.departments || 0 }}</div>
        </div>
        <div class="metric-card metric-card--small">
          <span class="metric-label">Completed (Month)</span>
          <div class="metric-value">{{ stats.completedAppointments || 0 }}</div>
        </div>
        <div class="metric-card metric-card--small">
          <span class="metric-label">Cancelled (Month)</span>
          <div class="metric-value">{{ stats.cancelledAppointments || 0 }}</div>
        </div>
      </div>

      <!-- ANALYTICS CHARTS - Key insights -->
      <div class="analytics-section">
        <div class="section-title">
          <h2>Key Analytics</h2>
          <p>Visual insights into hospital performance</p>
        </div>
        <div class="charts-grid">
          <div class="chart-card">
            <h3>Appointments Trend</h3>
            <p class="chart-subtitle">Monthly appointment history</p>
            <LineChart v-if="appointmentsTrendData.labels?.length" :data="appointmentsTrendData" />
            <div v-else class="chart-loading">
              <div class="spinner-small"></div>
              <span>Loading...</span>
            </div>
          </div>
          <div class="chart-card">
            <h3>Specialization Demand</h3>
            <p class="chart-subtitle">Appointments by specialty</p>
            <DoughnutChart v-if="specializationData.labels?.length" :data="specializationData" />
            <div v-else class="chart-loading">
              <div class="spinner-small"></div>
              <span>Loading...</span>
            </div>
          </div>
        </div>
      </div>

      <!-- DETAILED ANALYTICS - Collapsible Section -->
      <div class="detailed-analytics">
        <button @click="toggleDetailedAnalytics" class="analytics-toggle">
          <span>{{ showDetailedAnalytics ? '▼' : '▶' }} Detailed Analytics</span>
          <span class="toggle-hint">Monthly Activity breakdown</span>
        </button>
        <div v-if="showDetailedAnalytics" class="analytics-content">
          <div class="chart-card chart-card--wide">
            <h3>Monthly Activity</h3>
            <p class="chart-subtitle">New patients vs appointments breakdown</p>
            <BarChart v-if="monthlyStatsData.labels?.length" :data="monthlyStatsData" />
            <div v-else class="chart-loading">
              <div class="spinner-small"></div>
              <span>Loading...</span>
            </div>
          </div>
        </div>
      </div>

      <!-- QUICK ACTIONS - Bottom navigation -->
      <div class="quick-actions-bar">
        <router-link to="/admin/departments" class="quick-action-btn" title="Manage Departments">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 21h18"></path>
            <path d="M5 21V7l8-4 8 4v14"></path>
            <path d="M9 21v-4a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v4"></path>
          </svg>
          <span>Departments</span>
        </router-link>
        <router-link to="/admin/doctors" class="quick-action-btn" title="Manage Doctors">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
          </svg>
          <span>Doctors</span>
        </router-link>
        <router-link to="/admin/patients" class="quick-action-btn" title="Manage Patients">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
            <circle cx="9" cy="7" r="4"></circle>
          </svg>
          <span>Patients</span>
        </router-link>
        <router-link to="/admin/appointments" class="quick-action-btn" title="View Appointments">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
            <line x1="16" y1="2" x2="16" y2="6"></line>
            <line x1="8" y1="2" x2="8" y2="6"></line>
          </svg>
          <span>Appointments</span>
        </router-link>
        <button @click="generateReport" :disabled="reportLoading" class="quick-action-btn" title="Generate Report" aria-label="Generate monthly report">
          <svg v-if="!reportLoading" xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
            <polyline points="14 2 14 8 20 8"></polyline>
          </svg>
          <div v-else class="spinner-tiny"></div>
          <span>{{ reportLoading ? 'Generating...' : 'Report' }}</span>
        </button>
        <div class="dropdown">
          <button @click="toggleDropdown" class="quick-action-btn dropdown-toggle" title="Download Data" aria-label="Open export downloads">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
              <polyline points="7 10 12 15 17 10"></polyline>
              <line x1="12" y1="15" x2="12" y2="3"></line>
            </svg>
            <span>Download</span>
          </button>
          <div v-if="dropdownOpen" class="dropdown-menu">
            <button @click="downloadData('doctors')" class="dropdown-item" :disabled="downloadLoading">
              Doctors Report
            </button>
            <button @click="downloadData('patients')" class="dropdown-item" :disabled="downloadLoading">
              Patients Report
            </button>
            <button @click="downloadData('appointments')" class="dropdown-item" :disabled="downloadLoading">
              Appointments Report
            </button>
            <div class="dropdown-divider"></div>
            <button @click="downloadData('all')" class="dropdown-item dropdown-item--primary" :disabled="downloadLoading">
              Complete Export
            </button>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import { adminAPI } from '../../api/appointments'
import { useDialog } from '../../composables/useDialog'
import { LineChart, DoughnutChart, BarChart } from '../../components/Charts'
import { resolveFilenameFromDisposition, triggerBrowserDownload, parseBlobError } from '../../utils/download'

export default {
  name: 'DashboardView',
  components: {
    LineChart,
    DoughnutChart,
    BarChart
  },
  setup() {
    const { showSuccess, showError } = useDialog()
    return { showSuccess, showError }
  },
  data() {
    return {
      stats: {},
      loading: false,
      error: '',
      reportLoading: false,
      downloadLoading: false,
      reportTaskId: '',
      reportState: '',
      reportPollTimer: null,
      dropdownOpen: false,
      showDetailedAnalytics: false,
      globalSearchQuery: '',
      globalSearchResults: null,
      searchTimeout: null,
      appointmentsTrendData: {},
      specializationData: {},
      monthlyStatsData: {},
      lastUpdated: new Date().toLocaleTimeString()
    }
  },
  computed: {
    userRole() {
      const user = JSON.parse(localStorage.getItem('user') || '{}')
      return user.role
    }
  },
  activated() {
    this.loadDashboard()
    this.loadAnalytics()
  },
  watch: {
    '$route'(to, from) {
      this.loadDashboard()
      this.loadAnalytics()
    }
  },
  mounted() {
    this.loadDashboard()
    this.loadAnalytics()
    document.addEventListener('click', this.handleClickOutside)
    
    // Update last updated time every minute
    setInterval(() => {
      this.lastUpdated = new Date().toLocaleTimeString()
    }, 60000)
  },
  beforeUnmount() {
    document.removeEventListener('click', this.handleClickOutside)
    if (this.reportPollTimer) clearInterval(this.reportPollTimer)
  },
  methods: {
    async loadDashboard() {
      this.loading = true
      this.error = ''
      try {
        const response = await adminAPI.getDashboard()
        this.stats = response.data
      } catch (err) {
        this.error = err.response?.data?.error || 'Failed to load dashboard'
      } finally {
        this.loading = false
      }
    },
    async loadAnalytics() {
      try {
        const [trendRes, specRes, monthlyRes] = await Promise.all([
          adminAPI.getAppointmentsTrend(),
          adminAPI.getSpecializationDemand(),
          adminAPI.getMonthlyStats()
        ])
        this.appointmentsTrendData = trendRes.data
        this.specializationData = specRes.data
        this.monthlyStatsData = monthlyRes.data
      } catch (err) {
        this.showError('Failed to load analytics')
      }
    },
    toggleDetailedAnalytics() {
      this.showDetailedAnalytics = !this.showDetailedAnalytics
    },
    handleGlobalSearch() {
      if (this.searchTimeout) {
        clearTimeout(this.searchTimeout)
      }
      
      if (!this.globalSearchQuery.trim() || this.globalSearchQuery.length < 2) {
        this.globalSearchResults = null
        return
      }
      
      this.searchTimeout = setTimeout(async () => {
        try {
          const response = await adminAPI.search(this.globalSearchQuery)
          this.globalSearchResults = response.data
        } catch {
          this.globalSearchResults = null
        }
      }, 300)
    },
    clearGlobalSearch() {
      this.globalSearchQuery = ''
      this.globalSearchResults = null
    },
    async generateReport() {
      this.reportLoading = true
      try {
        const response = await adminAPI.generateMonthlyReport()
        this.reportTaskId = response.data.task_id
        this.reportState = 'PENDING'
        this.showSuccess('Monthly report generation started! Task ID: ' + response.data.task_id)
        this.startReportPolling()
      } catch (err) {
        this.showError(err.response?.data?.error || 'Failed to generate report')
      } finally {
        this.reportLoading = false
      }
    },
    startReportPolling() {
      if (this.reportPollTimer) clearInterval(this.reportPollTimer)
      this.reportPollTimer = setInterval(async () => {
        if (!this.reportTaskId) return
        try {
          const response = await adminAPI.getReportStatus(this.reportTaskId)
          const state = response.data.state
          this.reportState = state
          if (state === 'SUCCESS') {
            clearInterval(this.reportPollTimer)
            this.reportPollTimer = null
            this.showSuccess('Monthly report generation completed successfully')
          } else if (state === 'FAILURE') {
            clearInterval(this.reportPollTimer)
            this.reportPollTimer = null
            this.showError(response.data.error || 'Monthly report generation failed')
          }
        } catch {
          clearInterval(this.reportPollTimer)
          this.reportPollTimer = null
        }
      }, 3000)
    },
    toggleDropdown(event) {
      event.stopPropagation()
      this.dropdownOpen = !this.dropdownOpen
    },
    handleClickOutside(event) {
      if (!event.target.closest('.dropdown')) {
        this.dropdownOpen = false
      }
    },
    async downloadData(type) {
      this.dropdownOpen = false
      this.downloadLoading = true
      
      const downloadMethods = {
        doctors: adminAPI.downloadDoctorsReport,
        patients: adminAPI.downloadPatientsReport,
        appointments: adminAPI.downloadAppointmentsReport,
        all: adminAPI.downloadAllData
      }
      
      try {
        const response = await downloadMethods[type].call(adminAPI)
        const contentDisposition = response.headers['content-disposition']
        let filename = `${type}_report_${new Date().toISOString().split('T')[0]}.csv`
        filename = resolveFilenameFromDisposition(contentDisposition, filename)
        const mimeType = response.headers['content-type'] || (type === 'all' ? 'application/zip' : 'text/csv')
        const blob = new Blob([response.data], { type: mimeType })
        triggerBrowserDownload(blob, filename)
        this.showSuccess(`Report downloaded successfully!`)
      } catch (err) {
        const message = await parseBlobError(err)
        this.showError(message || `Failed to download report`)
      } finally {
        this.downloadLoading = false
      }
    }
  }
}
</script>

<style scoped>
:root {
  --color-primary: #3a82f6;
  --color-success: #10b981;
  --color-warning: #f59e0b;
  --color-info: #06b6d4;
  --color-danger: #ef4444;
  --color-white: #ffffff;
  --color-gray-50: #f9fafb;
  --color-gray-100: #f3f4f6;
  --color-gray-200: #e5e7eb;
  --color-gray-300: #d1d5db;
  --color-text-primary: #111827;
  --color-text-secondary: #6b7280;
  --color-text-muted: #9ca3af;
  --transition-fast: 150ms ease;
  --transition-base: 300ms ease;
  --radius-base: 8px;
  --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.05);
  --shadow-base: 0 1px 3px rgba(0, 0, 0, 0.1);
  --shadow-lg: 0 10px 25px rgba(0, 0, 0, 0.1);
}

.dashboard {
  display: flex;
  flex-direction: column;
  gap: 20px;
  animation: fadeIn 0.3s ease;
}

/* ===== HEADER ===== */
.dashboard-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: linear-gradient(135deg, var(--color-primary) 0%, #2563eb 100%);
  padding: 24px;
  border-radius: var(--radius-lg);
  color: var(--color-white);
}

.header-content h1 {
  color: var(--color-white);
  font-size: 28px;
  font-weight: 700;
  margin: 0 0 4px;
}

.header-content p {
  margin: 0;
  opacity: 0.9;
  font-size: 14px;
}

.global-search {
  display: flex;
  align-items: center;
  background: rgba(255, 255, 255, 0.95);
  border-radius: var(--radius-base);
  padding: 10px 14px;
  width: 300px;
}

.global-search svg {
  color: var(--color-text-muted);
  margin-right: 10px;
  flex-shrink: 0;
}

.search-input {
  flex: 1;
  border: none;
  background: transparent;
  font-size: 14px;
  padding: 0;
}

.search-input:focus {
  outline: none;
}

.search-input::placeholder {
  color: var(--color-text-muted);
}

.search-clear {
  background: none;
  border: none;
  color: var(--color-text-muted);
  cursor: pointer;
  padding: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: color var(--transition-fast);
  margin-left: 8px;
}

.search-clear:hover {
  color: var(--color-text-primary);
}

/* ===== SEARCH RESULTS ===== */
.search-results-card {
  background: var(--color-white);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  padding: 20px;
  animation: slideDown 0.2s ease;
}

.search-results-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--color-gray-200);
}

.search-results-header h3 {
  margin: 0;
  font-size: 16px;
  color: var(--color-text-primary);
}

.close-results {
  background: none;
  border: none;
  color: var(--color-text-muted);
  cursor: pointer;
  font-size: 20px;
  transition: color var(--transition-fast);
}

.close-results:hover {
  color: var(--color-text-primary);
}

.search-section {
  margin-bottom: 16px;
}

.search-section:last-child {
  margin-bottom: 0;
}

.search-section h4 {
  margin: 0 0 10px;
  font-size: 12px;
  color: var(--color-text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  font-weight: 600;
}

.search-items {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.search-item {
  display: flex;
  flex-direction: column;
  padding: 10px 14px;
  background: var(--color-gray-50);
  border-radius: var(--radius-base);
  text-decoration: none;
  transition: all var(--transition-fast);
  min-width: 140px;
  border: 1px solid var(--color-gray-200);
}

.search-item:hover {
  background: var(--color-primary);
  color: var(--color-white);
  border-color: var(--color-primary);
  transform: translateY(-2px);
}

.item-name {
  font-weight: 600;
  color: inherit;
  font-size: 13px;
}

.item-meta {
  color: var(--color-text-muted);
  font-size: 12px;
  margin-top: 2px;
}

.search-item:hover .item-meta {
  color: rgba(255, 255, 255, 0.8);
}

.no-results {
  text-align: center;
  padding: 20px;
  color: var(--color-text-muted);
}

/* ===== ALERTS ===== */
.alert {
  padding: 16px;
  border-radius: var(--radius-base);
  animation: slideDown 0.3s ease;
}

.alert-danger {
  background-color: #fee2e2;
  color: #991b1b;
  border-left: 4px solid var(--color-danger);
}

/* ===== LOADING STATE ===== */
.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  color: var(--color-text-muted);
}

.spinner {
  width: 40px;
  height: 40px;
  border: 3px solid var(--color-gray-200);
  border-top-color: var(--color-primary);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin-bottom: 16px;
}

/* ===== KEY METRICS - Primary KPIs ===== */
.key-metrics {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}

.metric-card {
  background: var(--color-white);
  border-radius: var(--radius-lg);
  padding: 20px;
  box-shadow: var(--shadow-base);
  transition: all var(--transition-base);
  border: 1px solid var(--color-gray-200);
}

.metric-card:hover {
  box-shadow: var(--shadow-lg);
  transform: translateY(-2px);
}

.metric-card--large {
  padding: 24px;
  background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
}

.metric-card--primary {
  border-left: 4px solid var(--color-primary);
}

.metric-card--success {
  border-left: 4px solid var(--color-success);
}

.metric-card--warning {
  border-left: 4px solid var(--color-warning);
}

.metric-card--info {
  border-left: 4px solid var(--color-info);
}

.metric-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.metric-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.metric-icon {
  width: 24px;
  height: 24px;
  stroke: var(--color-text-muted);
  opacity: 0.6;
}

.metric-value {
  font-size: 32px;
  font-weight: 700;
  color: var(--color-text-primary);
  margin: 12px 0;
}

.metric-trend {
  font-size: 12px;
  color: var(--color-text-muted);
}

/* ===== SECONDARY METRICS - Summary stats ===== */
.secondary-metrics {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}

.metric-card--small {
  padding: 16px;
  text-align: center;
  background: var(--color-gray-50);
  border: 1px solid var(--color-gray-200);
}

.metric-card--small .metric-value {
  font-size: 24px;
  margin: 8px 0 4px;
}

.metric-card--small .metric-label {
  font-size: 12px;
}

/* ===== ANALYTICS SECTION ===== */
.analytics-section {
  background: var(--color-white);
  border-radius: var(--radius-lg);
  padding: 24px;
  box-shadow: var(--shadow-base);
}

.section-title {
  margin-bottom: 24px;
}

.section-title h2 {
  font-size: 20px;
  font-weight: 700;
  margin: 0 0 4px;
  color: var(--color-text-primary);
}

.section-title p {
  margin: 0;
  font-size: 14px;
  color: var(--color-text-secondary);
}

.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

.chart-card {
  background: var(--color-gray-50);
  border-radius: var(--radius-base);
  padding: 20px;
  border: 1px solid var(--color-gray-200);
}

.chart-card h3 {
  font-size: 16px;
  font-weight: 600;
  margin: 0 0 4px;
  color: var(--color-text-primary);
}

.chart-subtitle {
  font-size: 12px;
  color: var(--color-text-secondary);
  margin: 0 0 16px;
}

.chart-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  height: 200px;
  color: var(--color-text-muted);
}

.spinner-small {
  width: 20px;
  height: 20px;
  border: 2px solid var(--color-gray-200);
  border-top-color: var(--color-primary);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.spinner-tiny {
  width: 14px;
  height: 14px;
  border: 2px solid transparent;
  border-top-color: currentColor;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

/* ===== DETAILED ANALYTICS - Collapsible ===== */
.detailed-analytics {
  background: var(--color-white);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-base);
  overflow: hidden;
  border: 1px solid var(--color-gray-200);
}

.analytics-toggle {
  width: 100%;
  padding: 20px;
  background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
  border: none;
  cursor: pointer;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 16px;
  font-weight: 600;
  color: var(--color-text-primary);
  transition: background var(--transition-fast);
}

.analytics-toggle:hover {
  background: linear-gradient(135deg, #f1f5f9 0%, #e2e8f0 100%);
}

.toggle-hint {
  font-size: 12px;
  font-weight: 400;
  color: var(--color-text-secondary);
  margin-left: auto;
}

.analytics-content {
  padding: 24px;
  border-top: 1px solid var(--color-gray-200);
  animation: slideDown 0.3s ease;
}

.chart-card--wide {
  background: transparent;
  border: none;
  padding: 0;
}

/* ===== QUICK ACTIONS BAR - Bottom Navigation ===== */
.quick-actions-bar {
  display: flex;
  gap: 12px;
  padding: 20px;
  background: var(--color-white);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-base);
  border: 1px solid var(--color-gray-200);
  flex-wrap: wrap;
  justify-content: center;
}

.quick-action-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 16px;
  background: var(--color-gray-50);
  border: 1px solid var(--color-gray-200);
  border-radius: var(--radius-base);
  text-decoration: none;
  color: var(--color-text-primary);
  cursor: pointer;
  font-size: 12px;
  font-weight: 500;
  transition: all var(--transition-fast);
  white-space: nowrap;
}

.quick-action-btn:hover {
  background: var(--color-primary);
  color: var(--color-white);
  border-color: var(--color-primary);
  transform: translateY(-2px);
}

.quick-action-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
}

.quick-action-btn svg {
  width: 20px;
  height: 20px;
  stroke: currentColor;
}

.dropdown {
  position: relative;
}

.dropdown-toggle {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.dropdown-menu {
  position: absolute;
  bottom: 100%;
  left: 0;
  margin-bottom: 8px;
  min-width: 180px;
  background: var(--color-white);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-lg);
  border: 1px solid var(--color-gray-200);
  overflow: hidden;
  z-index: 10;
  animation: slideUp 0.2s ease;
}

.dropdown-item {
  display: block;
  width: 100%;
  padding: 12px 16px;
  background: transparent;
  border: none;
  font-size: 13px;
  color: var(--color-text-primary);
  cursor: pointer;
  transition: background var(--transition-fast);
  text-align: left;
}

.dropdown-item:hover:not(:disabled) {
  background: var(--color-gray-50);
}

.dropdown-item:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.dropdown-item--primary {
  color: var(--color-primary);
  font-weight: 600;
}

.dropdown-item--primary:hover:not(:disabled) {
  background: #dbeafe;
}

.dropdown-divider {
  height: 1px;
  background: var(--color-gray-200);
  margin: 4px 0;
}

/* ===== ANIMATIONS ===== */
@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes slideDown {
  from {
    opacity: 0;
    transform: translateY(-10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* ===== RESPONSIVE DESIGN ===== */
@media (max-width: 1400px) {
  .key-metrics {
    grid-template-columns: repeat(2, 1fr);
  }
  
  .secondary-metrics {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 1024px) {
  .dashboard-header {
    flex-direction: column;
    gap: 16px;
  }
  
  .global-search {
    width: 100%;
  }
  
  .key-metrics {
    grid-template-columns: repeat(2, 1fr);
  }
  
  .secondary-metrics {
    grid-template-columns: repeat(2, 1fr);
  }
  
  .charts-grid {
    grid-template-columns: 1fr;
  }
  
  .quick-actions-bar {
    justify-content: flex-start;
  }
}

@media (max-width: 768px) {
  .dashboard {
    gap: 16px;
  }
  
  .dashboard-header {
    padding: 16px;
  }
  
  .header-content h1 {
    font-size: 24px;
  }
  
  .global-search {
    width: 100%;
    margin-top: 12px;
  }
  
  .key-metrics {
    grid-template-columns: 1fr;
  }
  
  .secondary-metrics {
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
  }
  
  .metric-value {
    font-size: 24px;
  }
  
  .charts-grid {
    grid-template-columns: 1fr;
  }
  
  .quick-actions-bar {
    flex-direction: column;
    align-items: stretch;
  }
  
  .quick-action-btn {
    width: 100%;
    flex-direction: row;
    justify-content: center;
  }
  
  .dropdown-menu {
    left: auto;
    right: 0;
  }
}

@media (max-width: 480px) {
  .dashboard {
    gap: 12px;
  }
  
  .dashboard-header {
    padding: 12px;
  }
  
  .header-content h1 {
    font-size: 20px;
  }
  
  .header-content p {
    font-size: 12px;
  }
  
  .global-search {
    width: 100%;
    padding: 8px 10px;
  }
  
  .key-metrics {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  
  .secondary-metrics {
    grid-template-columns: 1fr;
    gap: 8px;
  }
  
  .metric-card--large {
    padding: 16px;
  }
  
  .metric-value {
    font-size: 20px;
  }
  
  .analytics-section {
    padding: 16px;
  }
  
  .quick-actions-bar {
    padding: 12px;
  }
}
</style>
