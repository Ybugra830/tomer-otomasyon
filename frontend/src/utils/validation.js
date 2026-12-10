export const IDENTITY_MIN_LENGTH = 6;
export const IDENTITY_MAX_LENGTH = 20;
export const TC_IDENTITY_LENGTH = 11;
export const PHONE_MIN_DIGITS = 10;
export const PHONE_MAX_DIGITS = 15;
export const PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_LENGTH = 64;

export const sanitizeTcIdentity = (value) =>
  String(value || '').replace(/[^A-Za-z0-9]/g, '').toUpperCase().slice(0, IDENTITY_MAX_LENGTH);

export const isValidTcIdentity = (value) =>
  /^[A-Za-z0-9]{6,20}$/.test(String(value || ''));

export const sanitizePhoneInput = (value) => {
  const raw = String(value || '');
  const hasLeadingPlus = raw.trimStart().startsWith('+');
  const digits = raw.replace(/\D/g, '').slice(0, PHONE_MAX_DIGITS);
  return hasLeadingPlus ? `+${digits}` : digits;
};

export const isValidPhone = (value) => {
  const raw = String(value || '').trim();
  if (!raw || /[a-zA-ZÇçĞğİıÖöŞşÜü]/.test(raw)) return false;
  if (!/^\+?\d+$/.test(raw)) return false;
  const digits = raw.replace(/\D/g, '');
  return digits.length >= PHONE_MIN_DIGITS && digits.length <= PHONE_MAX_DIGITS;
};

export const evaluatePasswordPolicy = (password) => {
  const value = String(password || '');
  const lengthValid = value.length >= PASSWORD_MIN_LENGTH && value.length <= PASSWORD_MAX_LENGTH;
  const hasUpper = /[A-ZÇĞİÖŞÜ]/.test(value);
  const hasLower = /[a-zçğıöşü]/.test(value);
  const hasDigit = /\d/.test(value);
  const hasSpecial = /[^A-Za-z0-9ÇçĞğİıÖöŞşÜü\s]/.test(value);

  return {
    lengthValid,
    hasUpper,
    hasLower,
    hasDigit,
    hasSpecial,
    isValid: lengthValid && hasUpper && hasLower && hasDigit && hasSpecial,
  };
};
