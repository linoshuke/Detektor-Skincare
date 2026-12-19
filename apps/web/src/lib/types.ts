export type Me = {
  uid: string
  email: string | null
  is_admin: boolean
  claims: Record<string, unknown>
}
