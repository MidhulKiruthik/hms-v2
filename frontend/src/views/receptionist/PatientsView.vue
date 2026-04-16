<template>
  <div class="receptionist-patients">
    <h1>Register Patient</h1>
    <form @submit.prevent="registerPatient" class="form">
      <input v-model="form.name" placeholder="Name" required />
      <input v-model="form.email" type="email" placeholder="Email" required />
      <input v-model="form.phone" placeholder="Phone" required />
      <input v-model="form.dob" type="date" required />
      <input v-model="form.gender" placeholder="Gender" />
      <button type="submit">Register</button>
    </form>
    <p v-if="message">{{ message }}</p>
    <p v-if="error" class="error">{{ error }}</p>
  </div>
</template>

<script>
import api from '../../api/axios'

export default {
  name: 'ReceptionistPatientsView',
  data() {
    return {
      form: {
        name: '',
        email: '',
        phone: '',
        dob: '',
        gender: ''
      },
      message: '',
      error: ''
    }
  },
  methods: {
    async registerPatient() {
      this.error = ''
      this.message = ''
      try {
        const { data } = await api.post('/receptionist/patients/register', this.form)
        this.message = data.message || 'Patient registered'
      } catch (e) {
        this.error = e.response?.data?.error || 'Failed to register patient'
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
