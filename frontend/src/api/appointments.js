import api from './axios'

export const departmentsAPI = {
  getAll() {
    return api.get('/public/departments')
  },

  // Admin only
  getAllAdmin() {
    return api.get('/admin/departments', { params: { _t: Date.now() } })
  },

  getById(id) {
    return api.get(`/admin/departments/${id}`)
  },

  create(data) {
    return api.post('/admin/departments', data)
  },

  update(id, data) {
    return api.put(`/admin/departments/${id}`, data)
  },

  delete(id) {
    return api.delete(`/admin/departments/${id}`)
  }
}

export const appointmentsAPI = {
  // Admin
  getAllAdmin() {
    return api.get(`/admin/appointments?_t=${Date.now()}`)
  },

  // Doctor
  getDoctorAppointments(fromDate, toDate) {
    const params = { _t: Date.now() }
    if (fromDate && toDate) {
      params.from_date = fromDate
      params.to_date = toDate
    }
    return api.get('/doctor/appointments', { params })
  },

  completeAppointment(appointmentId) {
    return api.post(`/doctor/appointments/${appointmentId}/complete?_t=${Date.now()}`)
  },

  cancelAppointment(appointmentId) {
    return api.post(`/doctor/appointments/${appointmentId}/cancel?_t=${Date.now()}`)
  },

  getDiagnosis(appointmentId) {
    return api.get(`/doctor/appointments/${appointmentId}/diagnosis?_t=${Date.now()}`)
  },

  saveDiagnosis(appointmentId, data) {
    return api.post(`/doctor/appointments/${appointmentId}/diagnosis`, data)
  },

  // Patient
  getPatientAppointments() {
    return api.get(`/patient/appointments?_t=${Date.now()}`)
  },

  getPatientAppointmentDetail(appointmentId) {
    return api.get(`/patient/appointments/${appointmentId}?_t=${Date.now()}`)
  },

  cancelPatientAppointment(appointmentId) {
    return api.post(`/patient/appointments/${appointmentId}/cancel?_t=${Date.now()}`)
  }
}

export const adminAPI = {
  getDashboard() {
    return api.get(`/admin/dashboard?_t=${Date.now()}`)
  },

  generateMonthlyReport() {
    return api.post('/admin/reports/generate')
  },

  getReportStatus(taskId) {
    return api.get(`/admin/reports/status/${taskId}?_t=${Date.now()}`)
  },

  downloadDoctorsReport() {
    return api.get('/admin/reports/download/doctors', {
      responseType: 'blob'
    })
  },

  downloadPatientsReport() {
    return api.get('/admin/reports/download/patients', {
      responseType: 'blob'
    })
  },

  downloadAppointmentsReport() {
    return api.get('/admin/reports/download/appointments', {
      responseType: 'blob'
    })
  },

  downloadAllData() {
    return api.get('/admin/reports/download/all', {
      responseType: 'blob'
    })
  },

  search(query) {
    return api.get('/admin/search', { params: { q: query, _t: Date.now() } })
  },

  getAppointmentsTrend() {
    return api.get(`/admin/analytics/appointments-trend?_t=${Date.now()}`)
  },

  getSpecializationDemand() {
    return api.get(`/admin/analytics/specialization-demand?_t=${Date.now()}`)
  },

  getMonthlyStats() {
    return api.get(`/admin/analytics/monthly-stats?_t=${Date.now()}`)
  }
}

export const doctorAPI = {
  getDashboard() {
    return api.get(`/doctor/dashboard?_t=${Date.now()}`)
  },

  getPatients() {
    return api.get(`/doctor/patients?_t=${Date.now()}`)
  },

  getPatientHistory(patientId) {
    return api.get(`/doctor/patients/${patientId}/history?_t=${Date.now()}`)
  },

  getAvailability(fromDate, toDate) {
    const params = { _t: Date.now() }
    if (fromDate && toDate) {
      params.from_date = fromDate
      params.to_date = toDate
    }
    return api.get('/doctor/availability', { params })
  },

  saveAvailability(data) {
    return api.post('/doctor/availability', data)
  },

  // Doctor profile
  getProfile() {
    return api.get(`/doctor/profile?_t=${Date.now()}`)
  },

  updateProfile(data) {
    return api.put('/doctor/profile', data)
  },

  getMonthlyReports() {
    return api.get(`/doctor/reports/monthly?_t=${Date.now()}`)
  },

  downloadMonthlyReport(filename) {
    return api.get(`/doctor/reports/monthly/${encodeURIComponent(filename)}`, {
      responseType: 'blob'
    })
  },

  downloadPatientData(patientId) {
    return api.get(`/doctor/patients/${patientId}/download`, {
      responseType: 'blob'
    })
  }
}

export const patientAPI = {
  getDashboard() {
    return api.get(`/patient/dashboard?_t=${Date.now()}`)
  },

  getProfile() {
    return api.get(`/patient/profile?_t=${Date.now()}`)
  },

  updateProfile(data) {
    return api.put('/patient/profile', data)
  },

  // Export treatment history (async with email notification)
  exportTreatmentHistory() {
    return api.post('/patient/export/treatment-history')
  },

  getExportStatus(taskId) {
    return api.get(`/patient/export/status/${taskId}?_t=${Date.now()}`)
  },

  downloadExport(filename) {
    return api.get(`/patient/export/download/${filename}`, {
      responseType: 'blob'
    })
  },

  // Direct download of patient's own data
  downloadMyData() {
    return api.get('/patient/data/download', {
      responseType: 'blob'
    })
  }
}

export default api
