import { createContext, useContext } from 'react'

// { email, role } ; role vaut « admin » ou « garde ». email est vide si la connexion est désactivée.
export const UserContext = createContext(null)
export const useUser = () => useContext(UserContext)
