export type Me = {
  uid: string
  email: string | null
  email_verified: boolean
  is_admin: boolean
  claims: Record<string, unknown>
}
