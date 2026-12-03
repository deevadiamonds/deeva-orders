/* Checks factory logins (and any Login ID containing the words in LOGIN_CHECK) when someone cannot sign in.
   Run by .github/workflows/login-check.yml. Prints one line per login: Login ID → account, role, factory, active,
   created, last sign-in. Never prints passwords, emails or phone numbers. */
const fs = require('fs');
const admin = require('firebase-admin');
admin.initializeApp({ credential: admin.credential.cert(JSON.parse(fs.readFileSync(process.env.GOOGLE_APPLICATION_CREDENTIALS, 'utf8'))) });
const db = admin.firestore(), auth = admin.auth();
const words = (process.env.LOGIN_CHECK || '').toLowerCase().split(/[\s,]+/).filter(Boolean);
const ist = ms => ms ? new Date(new Date(ms).getTime() + 5.5 * 3600e3).toISOString().slice(0, 16).replace('T', ' ') + ' IST' : 'never';
(async () => {
  const [logins, users, facs] = await Promise.all([db.collection('logins').get(), db.collection('users').get(), db.collection('factories').get()]);
  const U = {}; users.forEach(d => { U[d.id] = d.data(); });
  const F = {}; facs.forEach(d => { F[d.id] = d.data(); });
  console.log('Factories: ' + (Object.entries(F).map(([id, f]) => `${f.name}${f.active === false ? ' (off)' : ''}`).join(', ') || 'none'));
  let n = 0;
  for (const d of logins.docs) {
    const l = d.data(), u = U[l.uid] || null;
    const hit = words.some(w => d.id.includes(w) || ((u && u.name) || '').toLowerCase().includes(w)) || (u && u.role === 'factory');
    if (!hit) continue;
    n++;
    let a = 'NO sign-in account';
    try {
      const r = await auth.getUser(l.uid);
      a = (r.disabled ? 'account DISABLED' : 'account OK') + ' · created ' + ist(Date.parse(r.metadata.creationTime)) + ' · last sign-in ' + ist(r.metadata.lastSignInTime ? Date.parse(r.metadata.lastSignInTime) : 0);
    } catch (e) { a = 'NO sign-in account (' + e.code + ')'; }
    const fac = u && u.factoryId ? (F[u.factoryId] ? F[u.factoryId].name : 'MISSING factory ' + u.factoryId) : '-';
    console.log(`Login ID "${d.id}" → ${u ? `${u.name} · role ${u.role} · factory ${fac} · ${u.active === false ? 'login DISABLED' : 'active'}` : 'NO user record'} · ${a}`);
  }
  if (!n) console.log('No matching login found for: ' + (words.join(', ') || 'factory logins'));
})().catch(e => console.log('ERROR: ' + e.message));
