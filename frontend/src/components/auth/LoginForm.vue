<template>
  <div class="auth-form-wrapper" :style="cssVars">
    <h2 class="form-title">Welcome Back</h2>
    <p class="form-subtitle">
      Sign in as a patient, doctor or admin
    </p>

    <form @submit.prevent="handleSubmit">
      <div class="form-group">
        <label class="form-label">Username</label>
        <input
          v-model="username"
          type="text"
          class="form-input"
          placeholder="Enter your username"
          required
        />
      </div>

      <div class="form-group">
        <label class="form-label">Password</label>
        <div class="password-field">
          <input
            v-model="password"
            :type="showPassword ? 'text' : 'password'"
            class="form-input"
            placeholder="Enter your password"
            required
          />
          <button type="button" class="password-toggle" @click="showPassword = !showPassword" :aria-label="showPassword ? 'Hide password' : 'Show password'">
            {{ showPassword ? 'Hide' : 'Show' }}
          </button>
        </div>
      </div>

      <div v-if="errorMessage" class="error-message">
        {{ errorMessage }}
      </div>

      <button type="submit" class="submit-btn" :disabled="loading">
        <span v-if="loading" class="btn-loader"></span>
        <span v-else>Sign In</span>
      </button>
    </form>

    <p class="switch-text">
      New here?
      <a @click.prevent="$emit('signup')">Create an account</a>
    </p>
  </div>
</template>

<script>
export default {
  name: 'LoginForm',
  emits: ['submit', 'signup'],
  data() {
    return {
      username: '',
      password: '',
      showPassword: false,
      errorMessage: '',
      loading: false
    }
  },
  computed: {
    roleColors() {
      const userStr = localStorage.getItem('user')
      const role = userStr ? JSON.parse(userStr).role : null
      
      const themes = {
        patient: { primary: '#2563EB', primaryDark: '#1D4ED8', shadow: 'rgba(37, 99, 235, 0.3)', shadowSm: 'rgba(37, 99, 235, 0.1)' },
        doctor: { primary: '#059669', primaryDark: '#047857', shadow: 'rgba(5, 150, 105, 0.3)', shadowSm: 'rgba(5, 150, 105, 0.1)' },
        admin: { primary: '#7C3AED', primaryDark: '#6D28D9', shadow: 'rgba(124, 58, 237, 0.3)', shadowSm: 'rgba(124, 58, 237, 0.1)' }
      }
      
      return themes[role] || themes.patient
    },
    cssVars() {
      return {
        '--login-primary': this.roleColors.primary,
        '--login-primary-dark': this.roleColors.primaryDark,
        '--login-shadow': this.roleColors.shadow,
        '--login-shadow-sm': this.roleColors.shadowSm
      }
    }
  },
  methods: {
    async handleSubmit() {
      this.errorMessage = ''
      this.loading = true

      if (!this.username || !this.password) {
        this.errorMessage = 'Please fill in all fields'
        this.loading = false
        return
      }

      try {
        await new Promise((resolve, reject) => {
          this.$emit('submit', {
            username: this.username,
            password: this.password,
            resolve,
            reject
          })
        })
      } catch (err) {
        this.errorMessage = err.message || 'Login failed'
      } finally {
        this.loading = false
      }
    }
  }
}
</script>

<style scoped>
.auth-form-wrapper {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

form {
  width: 100%;
}

.form-title {
  font-size: 44px;
  font-weight: 800;
  color: var(--color-text-primary);
  margin-bottom: 12px;
}

.form-subtitle {
  font-size: 20px;
  color: var(--color-text-secondary);
  margin-bottom: 35px;
}

.form-group {
  width: 100%;
  margin-bottom: 20px;
  text-align: left;
}

.form-label {
  display: block;
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 10px;
  color: var(--color-text-primary);
}

.form-input {
  width: 100%;
  padding: 16px;
  font-size: 16px;
  border: 2px solid var(--color-gray-200);
  border-radius: 12px;
  background: var(--color-white);
  transition: all 0.3s ease;
}

.form-input:focus {
  outline: none;
  border-color: var(--login-primary);
  box-shadow: 0 0 0 3px var(--login-shadow-sm);
}

.password-field {
  position: relative;
}

.password-toggle {
  position: absolute;
  right: 10px;
  top: 50%;
  transform: translateY(-50%);
  border: none;
  background: transparent;
  color: var(--login-primary);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
}

.error-message {
  color: var(--color-danger);
  margin-top: 10px;
  font-size: 15px;
  font-weight: 600;
  text-align: left;
  animation: shake 0.3s ease;
}

.submit-btn {
  width: 100%;
  padding: 18px;
  font-size: 18px;
  background: linear-gradient(135deg, var(--login-primary), var(--login-primary-dark));
  color: white;
  border: none;
  border-radius: 12px;
  font-weight: 700;
  cursor: pointer;
  margin-top: 15px;
  transition: all 0.3s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 56px;
}

.submit-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 10px 20px var(--login-shadow);
}

.submit-btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.btn-loader {
  width: 20px;
  height: 20px;
  border: 2px solid transparent;
  border-top-color: currentColor;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}

.switch-text {
  margin-top: 18px;
  font-size: 16px;
  color: var(--color-text-secondary);
}

.switch-text a {
  color: var(--login-primary);
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
}

.switch-text a:hover {
  text-decoration: underline;
}

@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-5px); }
  75% { transform: translateX(5px); }
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
