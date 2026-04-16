<template>
  <div class="receptionist-appointments">
    <h1>Manage Appointments</h1>
    <form @submit.prevent="bookAppointment" class="form">
      <input v-model="form.patient_id" placeholder="Patient ID" required />
      <input v-model="form.date" type="date" required />
      <input v-model="form.time" type="time" required />
      <input v-model="form.specialization" placeholder="Specialization" />
      <input v-model="form.doctor_id" placeholder="Doctor ID (optional)" />
      <textarea v-model="form.reason" placeholder="Reason"></textarea>
      <button type="submit">Create Appointment</button>
    </form>
    <p v-if="message">{{ message }}</p>
    <p v-if="error" class="error">{{ error }}</p>
  </div>
</template>

<script>
import api from '../../api/axios'

export default {
  name: 'ReceptionistAppointmentsView',
  data() {
    return {
      form: {
        patient_id: '',
        date: '',
        time: '',
        specialization: '',
        doctor_id: '',
        reason: ''
      },
      message: '',
      error: ''
    }
  },
  methods: {
    async bookAppointment() {
      this.error = ''
      this.message = ''
      try {
        const payload = { ...this.form }
        if (!payload.doctor_id) delete payload.doctor_id
        if (!payload.specialization) delete payload.specialization
        const { data } = await api.post('/receptionist/appointments/manage', payload)
        this.message = data.message || 'Appointment created'
      } catch (e) {
        this.error = e.response?.data?.error || 'Failed to create appointment'
      }
    }
  }
}
</script>

<style scoped>
.form {
  display: grid;
  gap: 10px;
  max-width: 520px;
}

input,
textarea,
button {
  padding: 10px;
  border-radius: 8px;
  border: 1px solid #d1d5db;
}

button {
  background: #0f766e;
  color: #fff;
  border: none;
}

.error {
  color: #dc2626;
}
</style>
