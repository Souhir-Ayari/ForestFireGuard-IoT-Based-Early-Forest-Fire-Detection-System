import { initializeApp } from 'firebase/app'
import {
  browserLocalPersistence, initializeAuth, onAuthStateChanged, signInWithEmailAndPassword, signOut,
} from 'firebase/auth'
import { setTokenProvider } from './api'

let auth = null

// Appelle `onChange` avec l'utilisateur Firebase, ou null s'il n'est pas connecté
export function startAuth(apiKey, onChange) {
  auth ??= initializeAuth(initializeApp({ apiKey }), { persistence: browserLocalPersistence })
  return onAuthStateChanged(auth, (user) => {
    // getIdToken renouvelle tout seul le jeton, valable une heure
    setTokenProvider(user ? () => user.getIdToken() : null)
    onChange(user)
  })
}

const ERRORS = {
  'auth/invalid-credential': 'E-mail ou mot de passe incorrect.',
  'auth/invalid-login-credentials': 'E-mail ou mot de passe incorrect.',
  'auth/user-not-found': 'E-mail ou mot de passe incorrect.',
  'auth/wrong-password': 'E-mail ou mot de passe incorrect.',
  'auth/invalid-email': "Cette adresse e-mail n'est pas valide.",
  'auth/user-disabled': 'Ce compte est désactivé.',
  'auth/too-many-requests': 'Trop de tentatives. Attends quelques minutes.',
  'auth/configuration-not-found': "Authentication n'est pas activé dans la console Firebase.",
  'auth/operation-not-allowed': "La connexion par e-mail n'est pas activée dans la console Firebase.",
  'auth/api-key-not-valid.-please-pass-a-valid-api-key.': 'FIREBASE_WEB_API_KEY est incorrecte dans server/.env.',
  'auth/network-request-failed': 'Pas de connexion à Internet.',
}

export async function login(email, password) {
  try {
    await signInWithEmailAndPassword(auth, email, password)
  } catch (e) {
    throw new Error(ERRORS[e.code] ?? `Connexion impossible (${e.code})`)
  }
}

export const logout = () => signOut(auth)
