const DEV_TOKEN_KEY = 'detektor-skincare.dev-token'

export function getDevToken() {
  const saved = localStorage.getItem(DEV_TOKEN_KEY)
  if (saved) return saved

  const token = crypto.randomUUID()
  localStorage.setItem(DEV_TOKEN_KEY, token)
  return token
}

export function clearDevToken() {
  localStorage.removeItem(DEV_TOKEN_KEY)
}
