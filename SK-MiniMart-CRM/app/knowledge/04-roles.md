title: Roles and security
audience: public
lang: en

## Roles
Owner: sees everything in the company, approves access, discounts and exports. Admin: runs the system (users, mail, WhatsApp, agent rules). Department head: sees all records of their department; the Accounts head sees every deal for billing; the Marketing head sees all contacts for consent and journeys. Team manager: sees their own team's records. Team member: sees only records assigned to them, with phone numbers partly hidden. Viewer: read only.

## Departments
Every company has departments such as Sales & leads, Accounts & billing, Marketing and Customer support. Each department has a head. The menus a person sees depend on their department: an accounts person sees accounts, opportunities, products and reports, while a marketing person sees contacts, segments, journeys and templates.

## How data stays separate between companies
Every record carries its company. Every page and every search first filters by the signed-in person's company, then by what their role may see. A record from another company, or one outside your role, simply shows as "Not found". On PostgreSQL, row-level security policies add a second lock inside the database.

## Sign-in protection
Passwords are stored as bcrypt hashes, never as plain text. After 5 wrong tries the account locks for 15 minutes. Owner and Admin can turn on a 6-digit authenticator code. Sessions end after 8 hours. Every form has a hidden anti-forgery token. Every sign-in, export, role change and approval is written to the audit log.
