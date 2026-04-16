<template>
  <div class="dashboard">
    <!-- Page Header with Gradient -->
    <div class="dashboard-header">
      <div class="header-content">
        <h1>Patient Dashboard</h1>
        <p>Welcome back! Manage your health appointments.</p>
      </div>
      <div class="header-icon">
        <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
          <circle cx="9" cy="7" r="4"></circle>
        </svg>
      </div>
    </div>

    <!-- Loading/Error States -->
    <div v-if="loading" class="loading-state">
      <div class="spinner"></div>
      <p>Loading dashboard...</p>
    </div>

    <div v-if="error" class="alert alert-danger">
      {{ error }}
    </div>

    <!-- Stats Grid -->
    <div v-if="!loading" class="key-metrics stats-grid">
      <div class="stat-card-item" style="--delay: 0">
        <div class="stat-card-icon stat-card-icon--primary">
          <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
            <line x1="16" y1="2" x2="16" y2="6"></line>
            <line x1="8" y1="2" x2="8" y2="6"></line>
            <line x1="3" y1="10" x2="21" y2="10"></line>
          </svg>
        </div>
        <div class="stat-card-content">
          <span class="stat-label">Upcoming Appointments</span>
          <span class="stat-value">{{ stats.upcomingCount || 0 }}</span>
        </div>
      </div>

      <div class="stat-card-item" style="--delay: 1">
        <div class="stat-card-icon stat-card-icon--success">
          <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
            <polyline points="22 4 12 14.01 9 11.01"></polyline>
          </svg>
        </div>
        <div class="stat-card-content">
          <span class="stat-label">Completed Visits</span>
          <span class="stat-value">{{ stats.completedCount || 0 }}</span>
        </div>
      </div>

      <div class="stat-card-item" style="--delay: 2">
        <div class="stat-card-icon stat-card-icon--warning">
          <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
          </svg>
        </div>
        <div class="stat-card-content">
          <span class="stat-label">Today's Appointments</span>
          <span class="stat-value">{{ stats.todayAppointmentsCount || 0 }}</span>
        </div>
      </div>

      <div class="stat-card-item" style="--delay: 3">
        <div class="stat-card-icon stat-card-icon--info">
          <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10"></circle>
            <line x1="12" y1="16" x2="12" y2="12"></line>
            <line x1="12" y1="8" x2="12.01" y2="8"></line>
          </svg>
        </div>
        <div class="stat-card-content">
          <span class="stat-label">Pending Appointments</span>
          <span class="stat-value">{{ stats.pendingCount || 0 }}</span>
        </div>
      </div>
    </div>

    <!-- Quick Actions -->
    <div v-if="!loading" class="quick-actions analytics-section">
      <div class="section-title section-header">
        <h2>Quick Actions</h2>
        <p>Manage your healthcare</p>
      </div>
      <div class="actions-grid">
        <router-link to="/patient/doctors" class="action-card">
          <div class="action-icon">
            <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
            </svg>
          </div>
          <span>Find Doctors</span>
        </router-link>
        <router-link to="/patient/appointments" class="action-card">
          <div class="action-icon">
            <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
              <line x1="16" y1="2" x2="16" y2="6"></line>
              <line x1="8" y1="2" x2="8" y2="6"></line>
            </svg>
          </div>
          <span>My Appointments</span>
        </router-link>
        <router-link to="/patient/profile" class="action-card">
          <div class="action-icon">
            <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
              <circle cx="12" cy="7" r="4"></circle>
            </svg>
          </div>
          <span>My Profile</span>
        </router-link>
        <button @click="downloadMyData" :disabled="exportLoading" class="action-card action-card--btn">
          <div class="action-icon">
            <svg v-if="!exportLoading" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
              <polyline points="7 10 12 15 17 10"></polyline>
              <line x1="12" y1="15" x2="12" y2="3"></line>
            </svg>
            <div v-else class="spinner-small"></div>
          </div>
          <span>{{ exportLoading ? 'Downloading...' : 'Download My Data' }}</span>
        </button>
        <button @click="startTreatmentExport" :disabled="jobLoading" class="action-card action-card--btn">
          <div class="action-icon">
            <svg v-if="!jobLoading" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
              <polyline points="7 10 12 15 17 10"></polyline>
              <line x1="12" y1="15" x2="12" y2="3"></line>
            </svg>
            <div v-else class="spinner-small"></div>
          </div>
          <span>{{ jobLoading ? 'Starting export...' : 'Export Treatment CSV' }}</span>
        </button>
      </div>
      <div v-if="exportTaskId" class="export-status">
        <strong>Export Task:</strong> {{ exportState }}
        <span v-if="exportProgress">({{ exportProgress }}%)</span>
      </div>
    </div>
  </div>
</template>

<script>
import { patientAPI } from '../../api/appointments'
import { useDialog } from '../../composables/useDialog'
import { resolveFilenameFromDisposition, triggerBrowserDownload, parseBlobError } from '../../utils/download'

export default {
  name: 'PatientDashboardView',
  setup() {
    const { showSuccess, showError } = useDialog()
    return { showSuccess, showError }
  },
  data() {
    return {
      stats: {
        upcomingCount: 0,
        completedCount: 0,
        todayAppointmentsCount: 0,
        pendingCount: 0
      },
      loading: false,
      error: '',
      exportLoading: false,
      jobLoading: false,
      exportTaskId: '',
      exportState: '',
      exportProgress: 0,
      pollTimer: null
    }
  },
  beforeUnmount() {
    if (this.pollTimer) clearInterval(this.pollTimer)
  },
  activated() {
    this.loadDashboard()
  },
  watch: {
    '$route'(to, from) {
      this.loadDashboard()
    }
  },
  mounted() {
    this.loadDashboard()
  },
  methods: {
    async loadDashboard() {
      this.loading = true
      this.error = ''
      try {
        const response = await patientAPI.getDashboard()
        const data = response.data
        this.stats = {
          upcomingCount: data.upcoming_count || 0,
          completedCount: data.completed_count || 0,
          todayAppointmentsCount: data.today_appointments_count || 0,
          pendingCount: data.pending_count || 0
        }
      } catch (err) {
        this.error = err.response?.data?.error || 'Failed to load dashboard'
      } finally {
        this.loading = false
      }
    },
    async downloadMyData() {
      this.exportLoading = true
      try {
        const response = await patientAPI.downloadMyData()
        const contentDisposition = response.headers['content-disposition']
        const filename = resolveFilenameFromDisposition(contentDisposition, `my_data_${new Date().toISOString().split('T')[0]}.csv`)
        const blob = new Blob([response.data], { type: 'text/csv' })
        triggerBrowserDownload(blob, filename)
        this.showSuccess('Your data has been downloaded successfully!')
      } catch (err) {
        const message = await parseBlobError(err)
        this.showError(message || 'Failed to download your data')
      } finally {
        this.exportLoading = false
      }
    },
    async startTreatmentExport() {
      this.jobLoading = true
      try {
        const response = await patientAPI.exportTreatmentHistory()
        this.exportTaskId = response.data.task_id
        this.exportState = 'PENDING'
        this.exportProgress = 0
        this.showSuccess('Treatment export started')
        this.startPollingExportStatus()
      } catch (err) {
        this.showError(err.response?.data?.error || 'Failed to start export')
      } finally {
        this.jobLoading = false
      }
    },
    startPollingExportStatus() {
      if (this.pollTimer) clearInterval(this.pollTimer)
      this.pollTimer = setInterval(async () => {
        if (!this.exportTaskId) return
        try {
          const response = await patientAPI.getExportStatus(this.exportTaskId)
          const data = response.data
          this.exportState = data.state
          if (data.progress?.percent != null) {
            this.exportProgress = data.progress.percent
          }

          if (data.state === 'SUCCESS') {
            clearInterval(this.pollTimer)
            this.pollTimer = null
            const filename = data.result?.file
            if (filename) {
              await this.downloadExportFile(filename)
            } else {
              this.showSuccess('Export completed')
            }
          } else if (data.state === 'FAILURE') {
            clearInterval(this.pollTimer)
            this.pollTimer = null
            this.showError(data.error || 'Export failed')
          }
        } catch (err) {
          clearInterval(this.pollTimer)
          this.pollTimer = null
          this.showError(err.response?.data?.error || 'Failed to check export status')
        }
      }, 2500)
    },
    async downloadExportFile(filename) {
      try {
        const response = await patientAPI.downloadExport(filename)
        const contentDisposition = response.headers['content-disposition']
        const resolvedName = resolveFilenameFromDisposition(contentDisposition, filename)
        const blob = new Blob([response.data], { type: 'text/csv' })
        triggerBrowserDownload(blob, resolvedName)
        this.showSuccess('Treatment history exported and downloaded successfully!')
      } catch (err) {
        const message = await parseBlobError(err)
        this.showError(message || 'Export completed but download failed')
      }
    }
  }
}
</script>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
  animation: fadeIn 0.3s ease;
}

.key-metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--space-lg);
}

.section-title h2 {
  margin: 0;
  font-size: var(--font-size-2xl);
}

.section-title p {
  margin-top: var(--space-xs);
  color: var(--color-text-secondary);
}

/* Header with Gradient */
.dashboard-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: linear-gradient(135deg, var(--color-primary) 0%, var(--color-primary-dark) 100%);
  padding: var(--space-xl);
  border-radius: var(--radius-lg);
  color: var(--color-white);
  box-shadow: var(--shadow-lg);
}

.header-content h1 {
  color: var(--color-white);
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-bold);
  margin: 0 0 var(--space-xs);
}

.header-content p {
  margin: 0;
  opacity: 0.9;
  font-size: var(--font-size-sm);
}

.header-icon {
  opacity: 0.3;
}

.header-icon svg {
  width: 64px;
  height: 64px;
}

/* Loading State */
.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-3xl);
  color: var(--color-text-muted);
}

.loading-state .spinner {
  width: 40px;
  height: 40px;
  border: 3px solid var(--color-gray-200);
  border-top-color: var(--color-primary);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin-bottom: var(--space-md);
}

/* Stats Grid */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--space-lg);
}

.stat-card-item {
  display: flex;
  align-items: center;
  gap: var(--space-base);
  padding: var(--space-lg);
  background: var(--color-white);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-base);
  transition: all var(--transition-base);
  animation: slideInUp 0.4s ease backwards;
  animation-delay: calc(var(--delay) * 0.1s);
}

.stat-card-item:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-lg);
}

.stat-card-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border-radius: var(--radius-md);
  flex-shrink: 0;
}

.stat-card-icon--primary {
  background: var(--color-primary-light);
  color: var(--color-primary);
}

.stat-card-icon--success {
  background: var(--color-success-light);
  color: var(--color-success);
}

.stat-card-icon--warning {
  background: var(--color-warning-light);
  color: var(--color-warning);
}

.stat-card-icon--info {
  background: var(--color-info-light);
  color: var(--color-info);
}

.stat-card-content {
  display: flex;
  flex-direction: column;
}

.stat-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  font-weight: var(--font-weight-medium);
}

.stat-value {
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-bold);
  color: var(--color-text-primary);
}

/* Quick Actions */
.quick-actions {
  background: var(--color-white);
  border-radius: var(--radius-lg);
  padding: var(--space-xl);
  box-shadow: var(--shadow-base);
}

.section-header {
  margin-bottom: var(--space-lg);
}

.section-header h2 {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
  margin: 0 0 var(--space-xs);
  color: var(--color-text-primary);
}

.section-header p {
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.actions-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: var(--space-base);
}

.action-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-lg);
  background: var(--color-gray-50);
  border-radius: var(--radius-base);
  text-decoration: none;
  color: var(--color-text-primary);
  transition: all var(--transition-base);
}

.action-card:hover {
  background: var(--color-primary-light);
  color: var(--color-primary);
  transform: translateY(-2px);
}

.action-card--btn {
  cursor: pointer;
  border: none;
  font-family: inherit;
}

.action-card--btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
  transform: none;
}

.spinner-small {
  width: 20px;
  height: 20px;
  border: 2px solid var(--color-gray-200);
  border-top-color: var(--color-primary);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.export-status {
  margin-top: 12px;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.action-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  background: var(--color-white);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-sm);
}

.action-card span {
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
}

/* Responsive */
@media (max-width: 1200px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .actions-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 768px) {
  .dashboard-header {
    flex-direction: column;
    text-align: center;
    gap: var(--space-md);
  }

  .header-icon {
    display: none;
  }

  .stats-grid {
    grid-template-columns: 1fr;
  }

  .actions-grid {
    grid-template-columns: 1fr;
  }
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes slideInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
