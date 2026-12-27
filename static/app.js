const state = {
  token: localStorage.getItem("nava_token"),
  user: null,
  tasks: [],
  mode: "login",
  editTaskId: null,
  recoveryToken: null,
}

const $ = (selector) => document.querySelector(selector)

function showToast(message, type = "success") {
  const toast = $("#toast")
  toast.textContent = message
  toast.className = `pointer-events-none fixed left-4 top-4 z-50 max-w-sm rounded-xl border px-4 py-3 text-sm font-bold shadow-sm ${type === "error" ? "border-red-200 bg-red-50 text-red-800" : "border-teal-200 bg-white text-ink"}`
  clearTimeout(showToast.timer)
  showToast.timer = setTimeout(() => toast.classList.add("hidden"), 4000)
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) }
  if (state.token) headers.Authorization = `Bearer ${state.token}`
  const response = await fetch(`/api/${path}`, { ...options, headers })
  const data = await response.json().catch(() => ({ ok: false, message: "پاسخ سرور قابل خواندن نیست" }))
  if (!response.ok || !data.ok) throw new Error(data.message || "خطایی رخ داد")
  return data.result
}

function setButtonLoading(button, loading, normalText) {
  button.disabled = loading
  button.textContent = loading ? "لطفاً صبر کنید..." : normalText
}

function setError(selector, message = "") {
  const element = $(selector)
  element.textContent = message
  element.classList.toggle("hidden", !message)
}

function setPrimaryView(viewId) {
  ["#auth-view", "#recovery-view", "#onboarding-view", "#app-view"].forEach((selector) => $(selector).classList.add("hidden"))
  $(viewId).classList.remove("hidden")
}

function closeDialog(selector) {
  const dialog = $(selector)
  if (dialog.open) dialog.close()
}

function clearSession() {
  localStorage.removeItem("nava_token")
  state.token = null
  state.user = null
  state.tasks = []
  state.recoveryToken = null
  closeDialog("#edit-dialog")
  closeDialog("#password-dialog")
}

function logout(showMessage = false) {
  clearSession()
  $("#auth-form").reset()
  setMode("login")
  setPrimaryView("#auth-view")
  if (showMessage) showToast("از حساب خارج شدید.")
}

function setMode(mode) {
  state.mode = mode
  const isLogin = mode === "login"
  $("#login-tab").className = `min-h-11 rounded-lg px-3 py-2 text-sm font-bold ${isLogin ? "bg-white text-ink" : "text-slate-600"}`
  $("#register-tab").className = `min-h-11 rounded-lg px-3 py-2 text-sm font-bold ${!isLogin ? "bg-white text-ink" : "text-slate-600"}`
  $("#login-tab").setAttribute("aria-selected", isLogin)
  $("#register-tab").setAttribute("aria-selected", !isLogin)
  $("#auth-heading").textContent = isLogin ? "خوش آمدید" : "حساب تازه بسازید"
  $("#auth-description").textContent = isLogin ? "برای ادامه وارد حساب خود شوید." : "اطلاعات بازیابی را هم وارد کنید تا در آینده بتوانید گذرواژه را بازیابی کنید."
  $("#auth-submit").textContent = isLogin ? "ورود به حساب" : "ساخت حساب"
  $("#password").autocomplete = isLogin ? "current-password" : "new-password"
  $("#register-recovery-fields").classList.toggle("hidden", isLogin)
  $("#forgot-password-button").classList.toggle("hidden", !isLogin)
  setError("#auth-error")
}

function escapeHtml(value) {
  const node = document.createElement("span")
  node.textContent = value || ""
  return node.innerHTML
}

function normalizeDigits(value) {
  return String(value || "")
    .replace(/[۰-۹]/g, (digit) => "۰۱۲۳۴۵۶۷۸۹".indexOf(digit))
    .replace(/[٠-٩]/g, (digit) => "٠١٢٣٤٥٦٧٨٩".indexOf(digit))
}

function jalaliToGregorian(year, month, day) {
  let jy = year + 1595
  let days = -355668 + (365 * jy) + (Math.floor(jy / 33) * 8) + Math.floor(((jy % 33) + 3) / 4)
  days += day + (month < 7 ? (month - 1) * 31 : ((month - 7) * 30) + 186)
  let gy = 400 * Math.floor(days / 146097)
  days %= 146097
  if (days > 36524) {
    gy += 100 * Math.floor((days - 1) / 36524)
    days = (days - 1) % 36524
    if (days >= 365) days += 1
  }
  gy += 4 * Math.floor(days / 1461)
  days %= 1461
  if (days > 365) {
    gy += Math.floor((days - 1) / 365)
    days = (days - 1) % 365
  }
  const monthDays = [0, 31, (gy % 4 === 0 && (gy % 100 !== 0 || gy % 400 === 0)) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
  let gm = 1
  while (gm <= 12 && days >= monthDays[gm]) {
    days -= monthDays[gm]
    gm += 1
  }
  return { year: gy, month: gm, day: days + 1 }
}

function gregorianToJalali(year, month, day) {
  const gy = year - 1600
  const gm = month - 1
  const gd = day - 1
  const monthDays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
  let dayCount = (365 * gy) + Math.floor((gy + 3) / 4) - Math.floor((gy + 99) / 100) + Math.floor((gy + 399) / 400)
  for (let index = 0; index < gm; index += 1) dayCount += monthDays[index]
  if (gm > 1 && ((year % 4 === 0 && year % 100 !== 0) || year % 400 === 0)) dayCount += 1
  dayCount += gd
  let jalaliDays = dayCount - 79
  const cycle = Math.floor(jalaliDays / 12053)
  jalaliDays %= 12053
  let jy = 979 + (33 * cycle) + (4 * Math.floor(jalaliDays / 1461))
  jalaliDays %= 1461
  if (jalaliDays >= 366) {
    jy += Math.floor((jalaliDays - 1) / 365)
    jalaliDays = (jalaliDays - 1) % 365
  }
  return jalaliDays < 186
    ? { year: jy, month: 1 + Math.floor(jalaliDays / 31), day: 1 + (jalaliDays % 31) }
    : { year: jy, month: 7 + Math.floor((jalaliDays - 186) / 30), day: 1 + ((jalaliDays - 186) % 30) }
}

function pad(value) {
  return String(value).padStart(2, "0")
}

function jalaliPartsToIso(year, month, day) {
  if (!Number.isInteger(year) || !Number.isInteger(month) || !Number.isInteger(day) || year < 1 || month < 1 || month > 12 || day < 1 || day > 31) return ""
  const gregorian = jalaliToGregorian(year, month, day)
  const reverse = gregorianToJalali(gregorian.year, gregorian.month, gregorian.day)
  if (reverse.year !== year || reverse.month !== month || reverse.day !== day) return ""
  const iso = `${gregorian.year}-${pad(gregorian.month)}-${pad(gregorian.day)}`
  const today = new Date()
  const todayIso = `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`
  return iso <= todayIso ? iso : ""
}

function syncBirthDate(inputId, hiddenId) {
  const input = $(`#${inputId}`)
  const hidden = $(`#${hiddenId}`)
  const numbers = normalizeDigits(input.value).match(/^(\d{1,4})\s*[\/-]\s*(\d{1,2})\s*[\/-]\s*(\d{1,2})$/)
  hidden.value = numbers ? jalaliPartsToIso(Number(numbers[1]), Number(numbers[2]), Number(numbers[3])) : ""
  return hidden.value
}

function setupBirthPicker(inputId, hiddenId) {
  const input = $(`#${inputId}`)
  const now = new Date()
  const maxDate = gregorianToJalali(now.getFullYear(), now.getMonth() + 1, now.getDate())
  input.addEventListener("change", () => syncBirthDate(inputId, hiddenId))
  if (!window.AzarDatepicker) return
  new window.AzarDatepicker({
    selector: `#${inputId}`,
    calendar: "jalali",
    mode: "date",
    inputFormat: "YYYY/MM/DD",
    outputFormat: "YYYY/MM/DD",
    rtl: true,
    showCalendarToggle: false,
    maxDate,
    placeholder: "انتخاب تاریخ",
    onSelect(data) {
      const iso = jalaliPartsToIso(data.year, data.month, data.day)
      $(`#${hiddenId}`).value = iso
    },
  })
}

function resolveDateOfBirth(inputId, hiddenId) {
  return $(`#${hiddenId}`).value || syncBirthDate(inputId, hiddenId)
}

const priorityLabels = { low: "کم", medium: "متوسط", high: "زیاد" }

function renderTasks() {
  $("#empty-state").classList.toggle("hidden", state.tasks.length > 0)
  $("#task-list").innerHTML = state.tasks.map((task) => {
    const statusText = task.status ? "انجام‌شده" : "ناتمام"
    const createdAt = new Date(task.createdAt).toLocaleDateString("fa-IR")
    const actions = `<button data-action="edit" data-task-id="${task.taskId}" type="button" class="min-h-11 rounded-xl border border-teal-200 px-3 py-2 text-sm font-bold text-brand hover:bg-teal-50 focus:outline-none focus:ring-4 focus:ring-teal-100">ویرایش</button><button data-action="delete" data-task-id="${task.taskId}" type="button" class="min-h-11 rounded-xl border border-red-200 px-3 py-2 text-sm font-bold text-red-700 hover:bg-red-50 focus:outline-none focus:ring-4 focus:ring-red-100">حذف</button>`
    return `<article class="task-enter rounded-2xl border border-teal-100 bg-white p-4 transition hover:border-teal-300"><div class="flex flex-wrap items-start justify-between gap-4"><div class="min-w-0 flex-1"><div class="flex flex-wrap items-center gap-2"><h3 class="break-words text-base font-black ${task.status ? "text-slate-500 line-through" : ""}">${escapeHtml(task.title)}</h3><span class="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-bold text-slate-500">شناسه ${task.taskId}</span><span class="rounded-md ${task.status ? "bg-teal-100 text-teal-900" : "bg-amber-100 text-amber-900"} px-2 py-0.5 text-xs font-bold">${statusText}</span>
      <span class="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-bold text-slate-700">اولویت: ${priorityLabels[task.priority]}</span></div>${task.description ? `<p class="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-slate-600">${escapeHtml(task.description)}</p>` : ""}<p class="mt-3 text-xs text-slate-500">ایجاد: ${createdAt}</p></div><label class="flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-slate-200 px-3 text-sm font-bold text-slate-700"><input class="task-status h-5 w-5 accent-teal-700" data-task-id="${task.taskId}" type="checkbox" ${task.status ? "checked" : ""} /><span>انجام شد</span></label></div><div class="mt-4 flex flex-wrap gap-2">${actions}</div></article>`
  }).join("")
}

async function loadTasks() {
  const query = new URLSearchParams()
  const search = $("#task-search").value.trim()
  if (search) query.set("search", search)
  state.tasks = await api(`tasks/?${query.toString()}`)
  renderTasks()
}

async function startApp() {
  setPrimaryView("#app-view")
  $("#welcome-text").textContent = `ورود به عنوان ${state.user.username}`
  await loadTasks()
}

function startOnboarding() {
  setPrimaryView("#onboarding-view")
  $("#onboarding-form").reset()
  setError("#onboarding-error")
  $("#onboarding-birth-date").focus()
}

async function authenticate() {
  const button = $("#auth-submit")
  const username = $("#username").value.trim()
  const password = $("#password").value
  if (!username || !password) return setError("#auth-error", "نام کاربری و گذرواژه را وارد کنید.")
  if (state.mode === "register" && (username.length < 3 || password.length < 6)) return setError("#auth-error", "نام کاربری حداقل ۳ و گذرواژه حداقل ۶ کاراکتر باشد.")
  const payload = { username, password }
  if (state.mode === "register") {
    const birthDate = resolveDateOfBirth("register-birth-date", "register-date-of-birth")
    const securityQuestion = $("#register-security-question").value
    const securityAnswer = $("#register-security-answer").value.trim()
    if (!birthDate || !securityQuestion || !securityAnswer) return setError("#auth-error", "همهٔ اطلاعات بازیابی را کامل و با تاریخ شمسی معتبر وارد کنید.")
    payload.dateOfBirth = birthDate
    payload.securityQuestion = securityQuestion
    payload.securityAnswer = securityAnswer
  }
  setError("#auth-error")
  setButtonLoading(button, true, state.mode === "login" ? "ورود به حساب" : "ساخت حساب")
  try {
    const result = await api(`auth/${state.mode === "login" ? "login" : "register"}/`, { method: "POST", body: JSON.stringify(payload) })
    state.token = result.token
    state.user = result.user
    localStorage.setItem("nava_token", state.token)
    if (state.user.recoveryComplete) await startApp()
    else startOnboarding()
  } catch (err) {
    setError("#auth-error", err.message)
  } finally {
    setButtonLoading(button, false, state.mode === "login" ? "ورود به حساب" : "ساخت حساب")
  }
}

function openRecovery() {
  $("#recovery-verify-form").reset()
  $("#recovery-reset-form").reset()
  $("#recovery-verify-form").classList.remove("hidden")
  $("#recovery-reset-form").classList.add("hidden")
  $("#recovery-description").textContent = "نام کاربری، تاریخ تولد و پاسخ پرسش امنیتی را وارد کنید."
  setError("#recovery-error")
  setPrimaryView("#recovery-view")
  $("#recovery-username").focus()
}

async function verifyRecovery() {
  const button = $("#recovery-verify-submit")
  const username = $("#recovery-username").value.trim()
  const dateOfBirth = resolveDateOfBirth("recovery-birth-date", "recovery-date-of-birth")
  const securityAnswer = $("#recovery-security-answer").value.trim()
  if (!username || !dateOfBirth || !securityAnswer) return setError("#recovery-error", "همهٔ فیلدها را با تاریخ شمسی معتبر کامل کنید.")
  setError("#recovery-error")
  setButtonLoading(button, true, "بررسی اطلاعات")
  try {
    const result = await api("auth/recover/verify/", { method: "POST", body: JSON.stringify({ username, dateOfBirth, securityAnswer }) })
    state.recoveryToken = result.recoveryToken
    $("#recovery-verify-form").classList.add("hidden")
    $("#recovery-reset-form").classList.remove("hidden")
    $("#recovery-description").textContent = "هویت شما تأیید شد؛ گذرواژهٔ تازه را وارد کنید."
    $("#recovery-new-password").focus()
  } catch (err) {
    setError("#recovery-error", err.message)
  } finally {
    setButtonLoading(button, false, "بررسی اطلاعات")
  }
}

async function resetRecoveredPassword() {
  const button = $("#recovery-reset-submit")
  const newPassword = $("#recovery-new-password").value
  const newPasswordConfirmation = $("#recovery-new-password-confirmation").value
  if (!newPassword || !newPasswordConfirmation) return setError("#recovery-error", "گذرواژهٔ جدید و تکرار آن را وارد کنید.")
  setError("#recovery-error")
  setButtonLoading(button, true, "ثبت گذرواژهٔ جدید")
  try {
    const result = await api("auth/recover/reset/", { method: "POST", body: JSON.stringify({ recoveryToken: state.recoveryToken, newPassword, newPasswordConfirmation }) })
    clearSession()
    setMode("login")
    setPrimaryView("#auth-view")
    showToast(result.message)
  } catch (err) {
    setError("#recovery-error", err.message)
  } finally {
    setButtonLoading(button, false, "ثبت گذرواژهٔ جدید")
  }
}

async function completeOnboarding() {
  const button = $("#onboarding-submit")
  const dateOfBirth = resolveDateOfBirth("onboarding-birth-date", "onboarding-date-of-birth")
  const securityQuestion = $("#onboarding-security-question").value
  const securityAnswer = $("#onboarding-security-answer").value.trim()
  if (!dateOfBirth || !securityQuestion || !securityAnswer) return setError("#onboarding-error", "همهٔ فیلدها را با تاریخ شمسی معتبر کامل کنید.")
  setError("#onboarding-error")
  setButtonLoading(button, true, "تکمیل و ادامه")
  try {
    const result = await api("auth/recovery-info/", { method: "PUT", body: JSON.stringify({ dateOfBirth, securityQuestion, securityAnswer }) })
    state.user = result.user
    await startApp()
    showToast("اطلاعات بازیابی با موفقیت ثبت شد.")
  } catch (err) {
    setError("#onboarding-error", err.message)
  } finally {
    setButtonLoading(button, false, "تکمیل و ادامه")
  }
}

async function createTask() {
  const button = $("#task-submit")
  const title = $("#task-title").value.trim()
  const description = $("#task-description").value.trim()
  const priority = $("#task-priority").value
  if (!title) return setError("#task-error", "عنوان کار نمی‌تواند خالی باشد.")
  setError("#task-error")
  setButtonLoading(button, true, "افزودن کار")
  try {
    await api("tasks/", { method: "POST", body: JSON.stringify({ title, description: description || null, priority }) })
    $("#task-form").reset()
    await loadTasks()
    showToast("کار جدید با موفقیت اضافه شد.")
  } catch (err) {
    setError("#task-error", err.message)
  } finally {
    setButtonLoading(button, false, "افزودن کار")
  }
}

function openEditDialog(taskId) {
  const task = state.tasks.find((item) => item.taskId === taskId)
  if (!task) return
  state.editTaskId = taskId
  $("#edit-task-title").value = task.title
  $("#edit-task-priority").value = task.priority
  $("#edit-task-description").value = task.description || ""
  setError("#edit-task-error")
  $("#edit-dialog").showModal()
  $("#edit-task-title").focus()
}

async function updateTask() {
  const button = $("#edit-task-submit")
  const title = $("#edit-task-title").value.trim()
  const description = $("#edit-task-description").value.trim()
  const priority = $("#edit-task-priority").value
  if (!title) return setError("#edit-task-error", "عنوان کار نمی‌تواند خالی باشد.")
  setError("#edit-task-error")
  setButtonLoading(button, true, "ذخیرهٔ تغییرات")
  try {
    await api(`tasks/${state.editTaskId}/`, { method: "PATCH", body: JSON.stringify({ title, description: description || null, priority }) })
    closeDialog("#edit-dialog")
    await loadTasks()
    showToast("تغییرات کار ذخیره شد.")
  } catch (err) {
    setError("#edit-task-error", err.message)
  } finally {
    setButtonLoading(button, false, "ذخیرهٔ تغییرات")
  }
}

async function updateTaskStatus(taskId, status, input) {
  input.disabled = true
  try {
    await api(`tasks/${taskId}/status/`, { method: "PATCH", body: JSON.stringify({ status }) })
    await loadTasks()
  } catch (err) {
    input.checked = !status
    showToast(err.message, "error")
  } finally {
    input.disabled = false
  }
}

async function deleteTask(taskId) {
  if (!window.confirm("این کار برای همیشه حذف شود؟ این عمل قابل بازگشت نیست.")) return
  try {
    await api(`tasks/${taskId}/`, { method: "DELETE", body: JSON.stringify({ confirm: true }) })
    await loadTasks()
    showToast("کار برای همیشه حذف شد.")
  } catch (err) {
    showToast(err.message, "error")
  }
}

function openPasswordDialog() {
  $("#change-password-form").reset()
  setError("#change-password-error")
  $("#password-dialog").showModal()
  $("#current-password").focus()
}

async function changePassword() {
  const button = $("#change-password-submit")
  const currentPassword = $("#current-password").value
  const newPassword = $("#new-password").value
  const newPasswordConfirmation = $("#new-password-confirmation").value
  if (!currentPassword || !newPassword || !newPasswordConfirmation) return setError("#change-password-error", "همهٔ فیلدها الزامی هستند.")
  setError("#change-password-error")
  setButtonLoading(button, true, "تغییر گذرواژه")
  try {
    const result = await api("auth/change-password/", { method: "POST", body: JSON.stringify({ currentPassword, newPassword, newPasswordConfirmation }) })
    logout()
    showToast(result.message)
  } catch (err) {
    setError("#change-password-error", err.message)
  } finally {
    setButtonLoading(button, false, "تغییر گذرواژه")
  }
}

function bindEvents() {
  $("#login-tab").addEventListener("click", () => setMode("login"))
  $("#register-tab").addEventListener("click", () => setMode("register"))
  $("#auth-form").addEventListener("submit", (event) => { event.preventDefault(); authenticate() })
  $("#password-toggle").addEventListener("click", () => {
    const input = $("#password")
    const visible = input.type === "text"
    input.type = visible ? "password" : "text"
    $("#password-toggle").setAttribute("aria-label", visible ? "نمایش گذرواژه" : "پنهان‌کردن گذرواژه")
  })
  $("#forgot-password-button").addEventListener("click", openRecovery)
  document.querySelectorAll(".back-to-auth").forEach((button) => button.addEventListener("click", () => { setPrimaryView("#auth-view"); $("#username").focus() }))
  $("#recovery-verify-form").addEventListener("submit", (event) => { event.preventDefault(); verifyRecovery() })
  $("#recovery-reset-form").addEventListener("submit", (event) => { event.preventDefault(); resetRecoveredPassword() })
  $("#onboarding-form").addEventListener("submit", (event) => { event.preventDefault(); completeOnboarding() })
  $("#onboarding-logout").addEventListener("click", () => logout(true))
  $("#task-form").addEventListener("submit", (event) => { event.preventDefault(); createTask() })
  $("#logout-button").addEventListener("click", () => logout(true))
  $("#change-password-button").addEventListener("click", openPasswordDialog)
  $("#change-password-form").addEventListener("submit", (event) => { event.preventDefault(); changePassword() })
  $("#close-password-dialog").addEventListener("click", () => closeDialog("#password-dialog"))
  $("#cancel-password-dialog").addEventListener("click", () => closeDialog("#password-dialog"))
  $("#close-edit-dialog").addEventListener("click", () => closeDialog("#edit-dialog"))
  $("#cancel-edit-dialog").addEventListener("click", () => closeDialog("#edit-dialog"))
  $("#edit-task-form").addEventListener("submit", (event) => { event.preventDefault(); updateTask() })
  let searchTimer
  $("#task-search").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(() => loadTasks().catch((err) => showToast(err.message, "error")), 300) })
  $("#task-list").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]")
    if (!button) return
    const taskId = Number(button.dataset.taskId)
    if (button.dataset.action === "edit") openEditDialog(taskId)
    if (button.dataset.action === "delete") deleteTask(taskId)
  })
  $("#task-list").addEventListener("change", (event) => {
    if (event.target.matches(".task-status")) updateTaskStatus(Number(event.target.dataset.taskId), event.target.checked, event.target)
  })
}

async function bootstrap() {
  setupBirthPicker("register-birth-date", "register-date-of-birth")
  setupBirthPicker("recovery-birth-date", "recovery-date-of-birth")
  setupBirthPicker("onboarding-birth-date", "onboarding-date-of-birth")
  bindEvents()
  if (!state.token) return
  try {
    const recoveryStatus = await api("auth/recovery-info/")
    state.user = { username: recoveryStatus.username, recoveryComplete: recoveryStatus.recoveryComplete }
    if (!recoveryStatus.recoveryComplete) return startOnboarding()
    state.user = await api("auth/me/")
    await startApp()
  } catch (err) {
    clearSession()
    showToast("جلسهٔ شما به پایان رسیده است.", "error")
  }
}

bootstrap()
