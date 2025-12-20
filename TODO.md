# TODO List for Fixing Signup and Login Issues

## 1. Fix Signup Form (templates/signup.html)
- [x] Add method="POST" to the form
- [x] Add name="username" to username input
- [x] Add name="email" to email input
- [x] Add name="mobile" to mobile input
- [x] Add name="password" to password input
- [x] Add name="confirm_password" to confirm password input
- [x] Add flashed messages display section (like in login.html)

## 2. Fix Login Form (templates/login.html)
- [x] Add password visibility toggle with eye icon for password field
- [x] Add JavaScript to toggle password visibility

## 3. Test Functionality
- [x] Test signup: User details should be stored in database
- [x] Test success message after signup
- [x] Test redirect to login after signup
- [x] Test login with password toggle
- [x] Test redirect to dashboard after login
- [x] Flask app starts successfully without errors
