import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { router } from '@/app/router'
import App from './App.vue'

// vue-sonner v2 memisahkan stylesheet (wajib diimpor).
import 'vue-sonner/style.css'
// Entry gaya: Tailwind v4 + tokens + tipografi + base.
import '@/shared/styles/main.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.mount('#app')
