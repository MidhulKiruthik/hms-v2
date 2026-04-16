<template>
  <div class="availability-page">
    <div class="page-header-gradient animate-fadeIn">
      <div class="header-content">
        <h1>Availability Schedule</h1>
        <p>Set your weekly working hours for patient appointments</p>
      </div>
      <div class="current-date">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
          <line x1="16" y1="2" x2="16" y2="6"></line>
          <line x1="8" y1="2" x2="8" y2="6"></line>
          <line x1="3" y1="10" x2="21" y2="10"></line>
        </svg>
        {{ formatDate(today) }}
      </div>
    </div>

    <div v-if="message" :class="['alert', 'animate-fadeIn', messageType === 'success' ? 'alert-success' : 'alert-danger']">
      <svg v-if="messageType === 'success'" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
        <polyline points="22 4 12 14.01 9 11.01"></polyline>
      </svg>
      <svg v-else xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <circle cx="12" cy="12" r="10"></circle>
        <line x1="12" y1="8" x2="12" y2="12"></line>
        <line x1="12" y1="16" x2="12.01" y2="16"></line>
      </svg>
      {{ message }}
    </div>

    <div class="content-card animate-scaleIn">
      <div class="week-nav">
        <button @click="previousWeek" class="nav-btn">
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="15 18 9 12 15 6"></polyline>
          </svg>
          Previous
        </button>
        <div class="week-info">
          <span class="week-label">{{ getWeekLabel() }}</span>
          <span class="week-dates">{{ getWeekDateRange() }}</span>
        </div>
        <button @click="nextWeek" class="nav-btn">
          Next
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="9 18 15 12 9 6"></polyline>
          </svg>
        </button>
      </div>

      <div class="quick-actions">
        <span class="quick-label">
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
          </svg>
          Quick Set:
        </span>
        <button @click="setWeekdays" class="quick-btn">Mon-Fri (Full)</button>
        <button @click="setWeekdaysHalf" class="quick-btn">Mon-Fri (Half)</button>
        <button @click="setAllDays" class="quick-btn">All Days</button>
        <button @click="clearAll" class="quick-btn quick-btn-clear">Clear All</button>
      </div>

      <div class="availability-grid">
        <div 
          v-for="(day, index) in weekDays" 
          :key="index" 
          class="day-card"
          :class="{ 
            'is-today': day.isToday, 
            'is-past': day.isPast,
            'is-available': availability[index].available
          }"
        >
          <div class="day-header" @click="toggleDay(index)">
            <div class="day-toggle">
              <div class="toggle-switch" :class="{ active: availability[index].available }">
                <div class="toggle-knob"></div>
              </div>
            </div>
            <div class="day-info">
              <span class="day-name">{{ day.dayName }}</span>
              <span class="day-date">{{ day.dateStr }}</span>
            </div>
            <span v-if="day.isToday" class="today-badge">Today</span>
          </div>

          <div v-if="availability[index].available" class="day-settings">
            <div class="settings-divider">
              <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="10"></circle>
                <polyline points="12 6 12 12 16 14"></polyline>
              </svg>
              Working Hours
            </div>
            
            <div class="time-row">
              <div class="time-field">
                <label>Start</label>
                <div class="time-input-wrapper">
                  <svg class="time-icon" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"></circle>
                    <polyline points="12 6 12 12 16 14"></polyline>
                  </svg>
                  <input type="time" v-model="availability[index].start_time" class="form-control" />
                </div>
              </div>
              <div class="time-separator">—</div>
              <div class="time-field">
                <label>End</label>
                <div class="time-input-wrapper">
                  <svg class="time-icon" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"></circle>
                    <polyline points="12 6 12 12 16 14"></polyline>
                  </svg>
                  <input type="time" v-model="availability[index].end_time" class="form-control" />
                </div>
              </div>
            </div>

            <div class="secondary-settings">
              <div class="setting-field">
                <label>
                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
                    <line x1="16" y1="2" x2="16" y2="6"></line>
                    <line x1="8" y1="2" x2="8" y2="6"></line>
                    <line x1="3" y1="10" x2="21" y2="10"></line>
                  </svg>
                  Duration
                </label>
                <select v-model="availability[index].slot_duration" class="form-control duration-select">
                  <option value="15">15 min</option>
                  <option value="30">30 min</option>
                  <option value="45">45 min</option>
                  <option value="60">60 min</option>
                </select>
              </div>
              <div class="setting-field break-field">
                <label>
                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M17 8h1a4 4 0 1 1 0 8h-1"></path>
                    <path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"></path>
                    <line x1="6" y1="2" x2="6" y2="4"></line>
                    <line x1="10" y1="2" x2="10" y2="4"></line>
                    <line x1="14" y1="2" x2="14" y2="4"></line>
                  </svg>
                  Break
                </label>
                <div class="break-time break-time-group">
                  <div class="time-input-wrapper">
                    <svg class="time-icon" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <circle cx="12" cy="12" r="10"></circle>
                      <polyline points="12 6 12 12 16 14"></polyline>
                    </svg>
                    <input type="time" v-model="availability[index].break_start" class="form-control" placeholder="Start" />
                  </div>
                  <span>—</span>
                  <div class="time-input-wrapper">
                    <svg class="time-icon" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <circle cx="12" cy="12" r="10"></circle>
                      <polyline points="12 6 12 12 16 14"></polyline>
                    </svg>
                    <input type="time" v-model="availability[index].break_end" class="form-control" placeholder="End" />
                  </div>
                </div>
              </div>
            </div>

            <div class="slots-preview">
              <div class="slots-info">
                <span class="slots-count">{{ calculateSlots(index) }}</span>
                <span class="slots-label">slots available</span>
              </div>
              <div class="slots-visual">
                <div 
                  v-for="n in Math.min(calculateSlots(index), 16)" 
                  :key="n" 
                  class="slot-dot"
                  :style="{ animationDelay: `${n * 50}ms` }"
                ></div>
                <span v-if="calculateSlots(index) > 16" class="slots-more">+{{ calculateSlots(index) - 16 }}</span>
              </div>
            </div>
          </div>

          <div v-else class="day-unavailable">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"></circle>
              <line x1="4.93" y1="4.93" x2="19.07" y2="19.07"></line>
            </svg>
            <span>Not Available</span>
          </div>
        </div>
      </div>

      <div class="action-bar">
        <div class="save-info">
          <div class="save-count">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
              <line x1="16" y1="2" x2="16" y2="6"></line>
              <line x1="8" y1="2" x2="8" y2="6"></line>
              <line x1="3" y1="10" x2="21" y2="10"></line>
            </svg>
            <strong>{{ getAvailableDaysCount() }}</strong> day(s) set for this week
          </div>
        </div>
        <button @click="saveAvailability" class="btn-save" :disabled="saving">
          <svg v-if="!saving" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path>
            <polyline points="17 21 17 13 7 13 7 21"></polyline>
            <polyline points="7 3 7 8 15 8"></polyline>
          </svg>
          <span v-if="saving" class="spinner"></span>
          {{ saving ? 'Saving...' : 'Save Schedule' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script>
import { doctorAPI } from '../../api/appointments'

export default {
  name: 'DoctorAvailabilityView',

  data() {
    return {
      weekDays: [],
      availability: [],
      message: '',
      messageType: '',
      weekOffset: 0,
      saving: false
    }
  },

  computed: {
    today() {
      return new Date().toISOString().split('T')[0]
    }
  },

  watch: {
    weekOffset() {
      this.generateWeekDays()
      this.loadAvailability()
    },
    $route() {
      this.generateWeekDays()
      this.loadAvailability()
    }
  },
  activated() {
    this.generateWeekDays()
    this.loadAvailability()
  },

  mounted() {
    this.generateWeekDays()
    this.loadAvailability()
  },

  methods: {
    getDefaultAvailability() {
      return {
        available: false,
        start_time: '09:00',
        end_time: '17:00',
        slot_duration: '30',
        break_start: '',
        break_end: ''
      }
    },

    generateWeekDays() {
      const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
      const today = new Date()
      today.setHours(0, 0, 0, 0)

      const currentDayOfWeek = today.getDay()
      const mondayOffset = currentDayOfWeek === 0 ? -6 : 1 - currentDayOfWeek
      const monday = new Date(today)
      monday.setDate(today.getDate() + mondayOffset + (this.weekOffset * 7))

      this.weekDays = []
      this.availability = []

      for (let i = 0; i < 7; i++) {
        const dayDate = new Date(monday)
        dayDate.setDate(monday.getDate() + i)

        const year = dayDate.getFullYear()
        const month = String(dayDate.getMonth() + 1).padStart(2, '0')
        const day = String(dayDate.getDate()).padStart(2, '0')
        const fullDate = `${year}-${month}-${day}`

        const isToday = dayDate.toDateString() === today.toDateString()
        const isPast = dayDate < today

        this.weekDays.push({
          dayName: days[i],
          dateStr: dayDate.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
          fullDate,
          isToday,
          isPast
        })
        this.availability.push(this.getDefaultAvailability())
      }
    },

    getWeekLabel() {
      if (this.weekOffset === 0) return 'This Week'
      if (this.weekOffset === 1) return 'Next Week'
      if (this.weekOffset === -1) return 'Previous Week'
      return `Week of ${this.weekDays[0]?.dateStr || ''}`
    },

    getWeekDateRange() {
      if (!this.weekDays.length) return ''
      const start = this.weekDays[0].fullDate
      const end = this.weekDays[6].fullDate
      const startDate = new Date(start)
      const endDate = new Date(end)
      const options = { month: 'short', day: 'numeric' }
      return `${startDate.toLocaleDateString('en-US', options)} - ${endDate.toLocaleDateString('en-US', options)}`
    },

    formatDate(dateStr) {
      return new Date(dateStr).toLocaleDateString('en-US', {
        weekday: 'long',
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      })
    },

    previousWeek() {
      this.weekOffset--
    },

    nextWeek() {
      this.weekOffset++
    },

    toggleDay(index) {
      if (this.weekDays[index].isPast) return
      this.availability[index].available = !this.availability[index].available
    },

    calculateSlots(index) {
      const a = this.availability[index]
      if (!a.available || !a.start_time || !a.end_time) return 0

      const [startH, startM] = a.start_time.split(':').map(Number)
      const [endH, endM] = a.end_time.split(':').map(Number)
      let totalMinutes = (endH * 60 + endM) - (startH * 60 + startM)
      if (totalMinutes <= 0) return 0

      let breakMinutes = 0
      if (a.break_start && a.break_end) {
        const [bStartH, bStartM] = a.break_start.split(':').map(Number)
        const [bEndH, bEndM] = a.break_end.split(':').map(Number)
        breakMinutes = (bEndH * 60 + bEndM) - (bStartH * 60 + bStartM)
        breakMinutes = Math.max(0, breakMinutes)
      }

      const duration = parseInt(a.slot_duration) || 30
      return Math.floor((totalMinutes - breakMinutes) / duration)
    },

    getAvailableDaysCount() {
      return this.availability.filter(a => a.available && !this.weekDays[this.availability.indexOf(a)].isPast).length
    },

    setWeekdays() {
      const weekdays = [0, 1, 2, 3, 4]
      this.setDaysAvailability(weekdays, '09:00', '17:00')
    },

    setWeekdaysHalf() {
      const weekdays = [0, 1, 2, 3, 4]
      this.setDaysAvailability(weekdays, '09:00', '13:00')
    },

    setAllDays() {
      const allDays = [0, 1, 2, 3, 4, 5, 6]
      this.setDaysAvailability(allDays, '09:00', '17:00')
    },

    clearAll() {
      this.availability.forEach((a, i) => {
        if (!this.weekDays[i].isPast) {
          a.available = false
        }
      })
    },

    setDaysAvailability(days, start, end) {
      days.forEach(i => {
        if (!this.weekDays[i].isPast) {
          this.availability[i].available = true
          this.availability[i].start_time = start
          this.availability[i].end_time = end
        }
      })
    },

    async loadAvailability() {
      if (!this.weekDays.length) return
      
      try {
        const fromDate = this.weekDays[0].fullDate
        const toDate = this.weekDays[6].fullDate
        const response = await doctorAPI.getAvailability(fromDate, toDate)
        const data = response.data || []

        for (let i = 0; i < this.availability.length; i++) {
          this.availability[i] = {
            available: false,
            start_time: '09:00',
            end_time: '17:00',
            slot_duration: '30',
            break_start: '',
            break_end: ''
          }
        }

        data.forEach(item => {
          const dayIndex = this.weekDays.findIndex(d => d.fullDate === item.date)
          if (dayIndex !== -1) {
            this.availability[dayIndex] = {
              available: true,
              start_time: item.start_time || '09:00',
              end_time: item.end_time || '17:00',
              slot_duration: String(item.slot_duration || 30),
              break_start: item.break_start || '',
              break_end: item.break_end || ''
            }
          }
        })
      } catch (err) {
        this.showMessage(err.response?.data?.error || 'Failed to load availability', 'danger')
      }
    },

    async saveAvailability() {
      this.saving = true
      try {
        const data = {}
        let hasValidEntry = false

        this.weekDays.forEach((day, i) => {
          if (day.isPast) return

          if (this.availability[i].available) {
            data[`available_${i}`] = true
            data[`start_time_${i}`] = this.availability[i].start_time
            data[`end_time_${i}`] = this.availability[i].end_time
            data[`slot_duration_${i}`] = this.availability[i].slot_duration
            data[`break_start_${i}`] = this.availability[i].break_start
            data[`break_end_${i}`] = this.availability[i].break_end
            data[`date_${i}`] = day.fullDate
            data[`day_of_week_${i}`] = day.dayName
            hasValidEntry = true
          }
        })

        if (!hasValidEntry) {
          this.showMessage('Please select at least one day', 'danger')
          this.saving = false
          return
        }

        await doctorAPI.saveAvailability(data)
        this.showMessage('Availability saved successfully!', 'success')
      } catch (err) {
        this.showMessage(err.response?.data?.error || 'Failed to save availability', 'danger')
      } finally {
        this.saving = false
      }
    },

    showMessage(msg, type) {
      this.message = msg
      this.messageType = type
      setTimeout(() => { this.message = '' }, 5000)
    }
  }
}
</script>

<style scoped>
.availability-page {
  max-width: 1200px;
  margin: 0 auto;
  padding: var(--space-lg);
  animation: fadeIn 0.4s ease;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.page-header-gradient {
  background: var(--color-primary);
  padding: var(--space-xl);
  border-radius: var(--radius-lg);
  margin-bottom: var(--space-xl);
  color: var(--color-white);
  display: flex;
  justify-content: space-between;
  align-items: center;
  box-shadow: var(--shadow-lg);
}

.header-content h1 {
  color: var(--color-white);
  margin-bottom: var(--space-xs);
  font-size: var(--font-size-2xl);
}

.header-content p {
  color: rgba(255, 255, 255, 0.9);
  margin: 0;
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-medium);
}

.current-date {
  background: rgba(255, 255, 255, 0.2);
  padding: var(--space-sm) var(--space-base);
  border-radius: var(--radius-base);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  display: flex;
  align-items: center;
  gap: var(--space-sm);
}

.content-card {
  background: var(--color-white);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  padding: var(--space-xl);
  border: 1px solid var(--color-gray-100);
}

.week-nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--space-lg);
  padding-bottom: var(--space-md);
  border-bottom: 2px solid var(--color-gray-100);
  position: relative;
}

.week-nav::after {
  content: '';
  position: absolute;
  bottom: -2px;
  left: 50%;
  transform: translateX(-50%);
  width: 60px;
  height: 2px;
  background: var(--color-primary);
  border-radius: 1px;
}

.nav-btn {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  padding: var(--space-sm) var(--space-base);
  background: var(--color-white);
  border: 2px solid var(--color-gray-200);
  border-radius: var(--radius-base);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  cursor: pointer;
  transition: all var(--transition-base);
  box-shadow: var(--shadow-sm);
}

.nav-btn:hover {
  background: var(--color-primary-light);
  border-color: var(--color-primary);
  color: var(--color-primary);
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

.nav-btn:active {
  transform: translateY(0);
}

.week-info {
  text-align: center;
  padding: var(--space-sm) var(--space-lg);
  background: linear-gradient(135deg, var(--color-gray-50) 0%, var(--color-gray-100) 100%);
  border-radius: var(--radius-base);
  border: 1px solid var(--color-gray-200);
}

.week-label {
  display: block;
  font-weight: var(--font-weight-bold);
  color: var(--color-text-primary);
  font-size: var(--font-size-lg);
}

.week-dates {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  font-weight: var(--font-weight-medium);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.quick-actions {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-xl);
  padding: var(--space-md);
  background: var(--color-gray-50);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-gray-200);
  flex-wrap: wrap;
}

.quick-label {
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  padding-right: var(--space-sm);
  border-right: 1px solid var(--color-gray-300);
  margin-right: var(--space-xs);
}

.quick-label svg {
  color: var(--color-warning);
}

.quick-btn {
  padding: var(--space-xs) var(--space-base);
  background: var(--color-white);
  border: 1px solid var(--color-gray-300);
  border-radius: var(--radius-base);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
  transition: all var(--transition-base);
}

.quick-btn:hover {
  background: var(--color-primary-light);
  border-color: var(--color-primary);
  color: var(--color-primary);
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

.quick-btn:active {
  transform: translateY(0);
}

.quick-btn-clear {
  margin-left: auto;
  color: var(--color-danger);
  border-color: var(--color-danger-light);
}

.quick-btn-clear:hover {
  background: var(--color-danger-light);
  border-color: var(--color-danger);
  color: var(--color-danger);
}

.availability-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: var(--space-lg);
  margin-bottom: var(--space-xl);
}

.day-card {
  background: var(--color-white);
  border: 2px solid var(--color-gray-200);
  border-radius: var(--radius-lg);
  overflow: hidden;
  transition: all var(--transition-base);
  box-shadow: var(--shadow-sm);
  position: relative;
}

.day-card:hover {
  border-color: var(--color-gray-300);
  box-shadow: var(--shadow-lg);
  transform: translateY(-4px);
}

.day-card.is-today {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px var(--color-primary-light), var(--shadow-md);
}

.day-card.is-past {
  opacity: 0.5;
  filter: grayscale(30%);
  transform: none !important;
}

.day-card.is-past:hover {
  transform: none !important;
}

.day-card.is-available {
  border-color: var(--color-success);
  background: var(--color-white);
}

.day-card.is-available:hover {
  border-color: var(--color-success);
  box-shadow: 0 0 0 3px var(--color-success-light), var(--shadow-lg);
}

.day-header {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-base);
  cursor: pointer;
  transition: all var(--transition-base);
  background: linear-gradient(135deg, var(--color-gray-50) 0%, var(--color-gray-100) 100%);
  border-bottom: 1px solid var(--color-gray-200);
}

.day-header:hover {
  background: linear-gradient(135deg, var(--color-gray-100) 0%, var(--color-gray-200) 100%);
}

.day-toggle {
  flex-shrink: 0;
}

.toggle-switch {
  width: 52px;
  height: 28px;
  background: var(--color-gray-300);
  border-radius: 14px;
  position: relative;
  transition: background 0.3s ease;
  cursor: pointer;
  box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.1);
}

.toggle-switch.active {
  background: linear-gradient(135deg, var(--color-success) 0%, #059669 100%);
}

.toggle-knob {
  width: 24px;
  height: 24px;
  background: var(--color-white);
  border-radius: 50%;
  position: absolute;
  top: 2px;
  left: 2px;
  transition: transform 0.3s cubic-bezier(0.68, -0.55, 0.265, 1.55);
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
}

.toggle-switch.active .toggle-knob {
  transform: translateX(24px);
}

.day-info {
  flex: 1;
}

.day-name {
  display: block;
  font-weight: var(--font-weight-bold);
  color: var(--color-text-primary);
  font-size: var(--font-size-base);
}

.day-date {
  display: block;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  font-weight: var(--font-weight-medium);
}

.today-badge {
  background: linear-gradient(135deg, var(--color-primary) 0%, var(--color-primary-dark) 100%);
  color: var(--color-white);
  padding: 4px var(--space-sm);
  border-radius: var(--radius-full);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-bold);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  box-shadow: var(--shadow-sm);
}

.day-settings {
  padding: var(--space-base);
  background: var(--color-gray-50);
  border-top: 1px solid var(--color-gray-200);
  animation: slideDown 0.3s ease;
}

/* Section divider */
.settings-divider {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-md);
  margin-top: var(--space-xs);
  padding: var(--space-xs) 0;
  color: var(--color-text-muted);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  position: relative;
}

.settings-divider::before,
.settings-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--color-gray-200));
}

.settings-divider::after {
  background: linear-gradient(90deg, var(--color-gray-200), transparent);
}

.settings-divider svg {
  color: var(--color-primary);
  flex-shrink: 0;
}

/* Time input wrapper for better styling */
.time-input-wrapper {
  position: relative;
  display: flex;
  align-items: center;
}

.time-input-wrapper .time-icon {
  position: absolute;
  left: 10px;
  color: var(--color-text-muted);
  pointer-events: none;
  z-index: 1;
  transition: color var(--transition-base);
}

.time-input-wrapper .form-control {
  padding-left: 36px;
}

.time-input-wrapper:hover .time-icon {
  color: var(--color-primary);
}

.time-input-wrapper:focus-within .time-icon {
  color: var(--color-primary);
}

/* Slot duration select styling */
.duration-select {
  font-weight: var(--font-weight-semibold);
  color: var(--color-primary);
}

/* Break time group styling */
.break-time-group {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
}

.break-time-group .form-control {
  font-size: var(--font-size-xs);
  padding: var(--space-xs) var(--space-sm);
  padding-left: 32px;
}

.break-time-group .time-icon {
  width: 14px;
  height: 14px;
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

.time-row {
  display: flex;
  align-items: flex-end;
  gap: var(--space-sm);
  margin-bottom: var(--space-md);
}

.time-field {
  flex: 1;
}

.time-field label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  margin-bottom: var(--space-xs);
  font-weight: var(--font-weight-medium);
}

.time-separator {
  padding-bottom: var(--space-lg);
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
}

.secondary-settings {
  display: grid;
  grid-template-columns: minmax(100px, 140px) 1fr;
  gap: var(--space-md);
  margin-bottom: var(--space-md);
  align-items: start;
}

.setting-field {
  width: 100%;
}

.setting-field label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  margin-bottom: var(--space-xs);
  font-weight: var(--font-weight-medium);
}

.break-time {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.break-time .time-input-wrapper {
  flex: 1;
  min-width: 0;
}

.break-time .time-input-wrapper .form-control {
  width: 100%;
  padding: var(--space-sm) var(--space-md);
  padding-left: 32px;
  font-size: var(--font-size-xs);
}

.break-time .time-input-wrapper .time-icon {
  width: 14px;
  height: 14px;
}

.break-time > span {
  flex-shrink: 0;
  color: var(--color-text-muted);
  font-weight: var(--font-weight-medium);
}

/* ===== Custom Form Controls ===== */
.form-control {
  width: 100%;
  min-width: 0;
  padding: var(--space-sm) var(--space-md);
  border: 2px solid var(--color-gray-200);
  border-radius: var(--radius-base);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-primary);
  background: var(--color-white);
  transition: all var(--transition-base);
  position: relative;
  appearance: none;
  -webkit-appearance: none;
}

.time-field .form-control,
.break-time .form-control {
  padding-left: 36px;
}

select.form-control {
  padding-left: var(--space-md);
  padding-right: 40px;
  cursor: pointer;
  background-color: var(--color-white);
  -webkit-appearance: none;
  -moz-appearance: none;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%236c757d' stroke-width='2'%3E%3Cpolyline points='6 9 12 15 18 9'%3E%3C/polyline%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 12px center;
}

select.form-control:focus {
  border-color: var(--color-primary);
}

select.form-control option {
  padding: var(--space-sm);
  background: var(--color-white);
  color: var(--color-text-primary);
}

.duration-select {
  min-width: 100%;
  width: 100%;
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}

.form-control:hover {
  border-color: var(--color-gray-300);
}

.form-control:focus {
  outline: none;
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px var(--color-primary-light);
}

.break-time .form-control {
  font-size: var(--font-size-xs);
}

/* Time input custom styling */
input[type="time"]::-webkit-calendar-picker-indicator {
  opacity: 0;
  position: absolute;
  right: 0;
  width: 100%;
  height: 100%;
  cursor: pointer;
}

input[type="time"] {
  position: relative;
}

/* Mobile form control styling */
@media (max-width: 768px) {
  .form-control {
    padding: var(--space-sm);
    font-size: var(--font-size-base);
  }

  .time-field .form-control,
  .time-input-wrapper .form-control {
    padding-left: 36px;
  }

  .time-input-wrapper .time-icon {
    left: 8px;
  }

  select.form-control {
    padding-right: 36px;
    background-position: right 12px center;
  }

  .secondary-settings {
    grid-template-columns: 1fr;
  }

  .duration-select {
    font-size: var(--font-size-base);
  }
}

.slots-preview {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-sm) var(--space-md);
  background: var(--color-gray-100);
  border-radius: var(--radius-base);
  border: 1px solid var(--color-gray-200);
  margin-top: var(--space-md);
}

.slots-info {
  display: flex;
  align-items: baseline;
  gap: var(--space-xs);
}

.slots-count {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-bold);
  color: var(--color-success);
}

.slots-label {
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
  font-weight: var(--font-weight-medium);
}

.slots-visual {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  align-items: center;
}

.slot-dot {
  width: 8px;
  height: 8px;
  background: var(--color-success);
  border-radius: 50%;
  animation: slotPop 0.3s ease backwards;
}

@keyframes slotPop {
  from {
    transform: scale(0);
    opacity: 0;
  }
  to {
    transform: scale(1);
    opacity: 1;
  }
}

.slots-more {
  font-size: var(--font-size-xs);
  color: var(--color-success);
  font-weight: var(--font-weight-semibold);
  background: var(--color-white);
  padding: 2px 8px;
  border-radius: var(--radius-full);
  box-shadow: var(--shadow-sm);
}

.day-unavailable {
  padding: var(--space-lg);
  text-align: center;
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
  border-top: 1px solid var(--color-gray-100);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-xs);
  background: linear-gradient(135deg, var(--color-gray-50) 0%, transparent 100%);
}

.day-unavailable svg {
  opacity: 0.4;
  color: var(--color-gray-400);
}

.day-card:not(.is-available) .day-unavailable {
  background: repeating-linear-gradient(
    45deg,
    var(--color-gray-50),
    var(--color-gray-50) 10px,
    var(--color-gray-100) 10px,
    var(--color-gray-100) 20px
  );
}

.action-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: var(--space-lg);
  padding: var(--space-lg);
  background: linear-gradient(135deg, var(--color-gray-50) 0%, var(--color-white) 100%);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-gray-200);
  margin-top: var(--space-lg);
}

.save-info {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.save-count {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-secondary);
  padding: var(--space-sm) var(--space-md);
  background: var(--color-white);
  border-radius: var(--radius-base);
  border: 1px solid var(--color-gray-200);
}

.save-count svg {
  color: var(--color-primary);
}

.save-count strong {
  color: var(--color-success);
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-bold);
}

.btn-save {
  display: inline-flex;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-md) var(--space-xl);
  background: var(--color-primary);
  color: var(--color-white);
  border: none;
  border-radius: var(--radius-base);
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-semibold);
  cursor: pointer;
  transition: all var(--transition-base);
  box-shadow: var(--shadow-md);
}

.btn-save:hover:not(:disabled) {
  background: var(--color-primary-hover);
  transform: translateY(-2px);
  box-shadow: var(--shadow-lg);
}

.btn-save:active:not(:disabled) {
  transform: translateY(0);
}

.btn-save:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.alert {
  padding: var(--space-md) var(--space-lg);
  border-radius: var(--radius-base);
  margin-bottom: var(--space-lg);
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-weight: var(--font-weight-medium);
}

.alert-success {
  background: var(--color-success-light);
  color: var(--color-success);
  border: 1px solid var(--color-success);
}

.alert-success svg {
  color: var(--color-success);
}

.alert-danger {
  background: var(--color-danger-light);
  color: var(--color-danger);
  border: 1px solid var(--color-danger);
}

.alert-danger svg {
  color: var(--color-danger);
}

@media (max-width: 768px) {
  .availability-page {
    padding: var(--space-md);
  }

  .page-header-gradient {
    flex-direction: column;
    gap: var(--space-md);
    text-align: center;
  }

  .week-nav {
    flex-wrap: wrap;
    gap: var(--space-sm);
    justify-content: center;
  }

  .availability-grid {
    grid-template-columns: 1fr;
  }

  .quick-actions {
    justify-content: center;
  }

  .quick-btn-clear {
    margin-left: 0;
    width: 100%;
  }

  .secondary-settings {
    grid-template-columns: 1fr;
    gap: var(--space-sm);
  }

  .time-row {
    flex-direction: column;
    gap: var(--space-sm);
  }

  .time-separator {
    display: none;
  }

  .time-field {
    width: 100%;
  }

  .break-time {
    flex-direction: column;
    gap: var(--space-sm);
  }

  .break-time > span {
    display: none;
  }

  .break-time .time-input-wrapper {
    width: 100%;
  }

  .action-bar {
    flex-direction: column;
    gap: var(--space-md);
  }

  .btn-save {
    width: 100%;
    justify-content: center;
  }

  .slots-preview {
    flex-direction: column;
    gap: var(--space-sm);
    text-align: center;
  }

  .slots-visual {
    justify-content: center;
  }
}
</style>
