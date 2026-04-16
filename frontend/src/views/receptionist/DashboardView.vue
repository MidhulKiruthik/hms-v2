<template>
  <div class="receptionist-dashboard">
    <h1>Receptionist Dashboard</h1>
    <div class="cards">
      <div class="card">
        <h3>Today Appointments</h3>
        <p>{{ stats.today_appointments }}</p>
      </div>
      <div class="card">
        <h3>Active Appointments</h3>
        <p>{{ stats.active_appointments }}</p>
      </div>
      <div class="card">
        <h3>Total Patients</h3>
        <p>{{ stats.total_patients }}</p>
      </div>
      <div class="card">
        <h3>Total Doctors</h3>
        <p>{{ stats.total_doctors }}</p>
      </div>
    </div>
  </div>
</template>

<script>
import api from '../../api/axios'

export default {
  name: 'ReceptionistDashboardView',
  data() {
    return {
      stats: {
        today_appointments: 0,
        active_appointments: 0,
        total_patients: 0,
        total_doctors: 0
      }
    }
  },
  async mounted() {
    try {
      const { data } = await api.get('/receptionist/dashboard')
      this.stats = data
    } catch (e) {
      // ignore; guard + backend message handles auth failures
    }
  }
}
</script>

<style scoped>
.cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.card {
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  padding: 16px;
  background: #ffffff;
}

.card h3 {
  margin: 0 0 8px;
  color: #1f2937;
  font-size: 14px;
}

.card p {
  margin: 0;
  font-size: 28px;
  font-weight: 700;
  color: #0f766e;
}
</style>
