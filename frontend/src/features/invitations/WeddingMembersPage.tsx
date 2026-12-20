import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import {
  invitationApi,
  type Invitation,
  type InvitationRole,
  type PermissionLevel,
  type WeddingMember,
} from './invitationApi'
import './invitations.css'

const modules = [
  ['wedding_details', 'Wedding details'],
  ['events', 'Events & schedule'],
  ['tasks', 'Tasks & responsibilities'],
  ['guests', 'Guests & invitations'],
  ['vendors', 'Vendors'],
  ['expenses', 'Expenses'],
  ['gallery', 'Photo gallery'],
  ['website', 'Wedding website'],
  ['activity', 'Activity log'],
] as const

function initials(value: string) {
  return value.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase() || 'CA'
}

function displayDate(value: string) {
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(value))
}

function roleLabel(role: InvitationRole) {
  return role === 'ADMIN' ? 'Administrator' : 'Planner / Manager'
}

function messageFor(error: unknown) {
  return error instanceof Error ? error.message : 'We could not complete this action. Please try again.'
}

export function WeddingMembersPage({
  weddingId,
  currentUserId,
  currentUserName,
  isAdmin,
  startInvite,
  onInviteConsumed,
}: {
  weddingId: string
  currentUserId: string
  currentUserName: string
  isAdmin: boolean
  startInvite: boolean
  onInviteConsumed: () => void
}) {
  const [members, setMembers] = useState<WeddingMember[]>([])
  const [invitations, setInvitations] = useState<Invitation[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [inviteOpen, setInviteOpen] = useState(false)
  const [revokeTarget, setRevokeTarget] = useState<Invitation>()
  const [removeTarget, setRemoveTarget] = useState<WeddingMember>()
  const [permissionTarget, setPermissionTarget] = useState<WeddingMember>()

  async function reload() {
    setLoading(true)
    setError('')
    try {
      const memberRequest = invitationApi.listMembers(weddingId)
      const invitationRequest = isAdmin ? invitationApi.listInvitations(weddingId) : Promise.resolve({ data: [] as Invitation[] })
      const [memberResult, invitationResult] = await Promise.all([memberRequest, invitationRequest])
      setMembers(memberResult.data)
      setInvitations(invitationResult.data)
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void reload() }, [weddingId, isAdmin])

  useEffect(() => {
    if (!startInvite || !isAdmin) return
    setInviteOpen(true)
    onInviteConsumed()
  }, [startInvite, isAdmin, onInviteConsumed])

  async function changeRole(member: WeddingMember, role: InvitationRole) {
    setError('')
    setNotice('')
    try {
      await invitationApi.changeMemberRole(weddingId, member.id, role)
      setNotice('Member role updated.')
      await reload()
    } catch (cause) {
      setError(messageFor(cause))
    }
  }

  async function revokeInvitation() {
    if (!revokeTarget) return
    try {
      await invitationApi.revokeInvitation(weddingId, revokeTarget.id)
      setNotice(`Invitation for ${revokeTarget.email} was revoked.`)
      setRevokeTarget(undefined)
      await reload()
    } catch (cause) {
      setError(messageFor(cause))
      setRevokeTarget(undefined)
    }
  }

  async function removeMember() {
    if (!removeTarget) return
    try {
      await invitationApi.removeMember(weddingId, removeTarget.id)
      setNotice('Member access was removed.')
      setRemoveTarget(undefined)
      await reload()
    } catch (cause) {
      setError(messageFor(cause))
      setRemoveTarget(undefined)
    }
  }

  const pending = invitations.filter((item) => item.status === 'PENDING')
  const history = invitations.filter((item) => item.status !== 'PENDING')

  return <section className="members-page">
    <header className="members-page-heading">
      <div>
        <p className="workspace-kicker">COLLABORATION</p>
        <h1>Wedding members &amp; permissions</h1>
        <p>Bring the people you trust together and plan every beautiful detail as one team.</p>
      </div>
      {isAdmin && <button className="members-primary" onClick={() => setInviteOpen(true)}>+ Invite organiser</button>}
    </header>

    {notice && <p className="members-notice" role="status">{notice}</p>}
    {error && <p className="members-error" role="alert">{error}</p>}

    <section className="members-card">
      <header><div><h2>Wedding members</h2><p>People who currently have access to your wedding workspace.</p></div></header>
      {loading ? <p className="members-empty">Loading wedding members…</p> : members.length === 0 ? <p className="members-empty">No active members were found.</p> : <div className="members-list">
        {members.map((member) => {
          const isCurrentUser = member.user_id === currentUserId
          const name = isCurrentUser ? currentUserName : 'Wedding organiser'
          return <article className="member-row" key={member.id}>
            <span className="member-avatar">{initials(name)}</span>
            <div className="member-main"><strong>{name}</strong><small>{isCurrentUser ? 'You · ' : ''}Joined {displayDate(member.joined_at)}</small></div>
            {isAdmin && !isCurrentUser ? <select aria-label={`Change ${name}'s role`} value={member.role} onChange={(event) => void changeRole(member, event.target.value as InvitationRole)}><option value="ADMIN">Administrator</option><option value="MANAGER">Planner / Manager</option></select> : <span className={`member-role member-role-${member.role.toLowerCase()}`}>{roleLabel(member.role)}</span>}
            {isAdmin && member.role === 'MANAGER' && <button className="members-text-action" onClick={() => setPermissionTarget(member)}>Permissions</button>}
            {isAdmin && !isCurrentUser && <button className="members-danger-action" onClick={() => setRemoveTarget(member)}>Remove</button>}
          </article>
        })}
      </div>}
    </section>

    {isAdmin && <>
      <section className="members-card">
        <header><div><h2>Pending invitations</h2><p>Invitations waiting for a response.</p></div></header>
        {loading ? <p className="members-empty">Loading invitations…</p> : pending.length === 0 ? <p className="members-empty">No invitations are waiting for a response.</p> : <div className="members-list">
          {pending.map((invitation) => <InvitationRow key={invitation.id} invitation={invitation} weddingId={weddingId} onNotice={setNotice} onError={setError} onReload={reload} onRevoke={setRevokeTarget} />)}
        </div>}
      </section>

      <section className="members-card">
        <header><div><h2>Invitation history</h2><p>Past organiser invitation outcomes.</p></div></header>
        {loading ? <p className="members-empty">Loading invitation history…</p> : history.length === 0 ? <p className="members-empty">There is no invitation history yet.</p> : <div className="members-list">
          {history.map((invitation) => <InvitationRow key={invitation.id} invitation={invitation} weddingId={weddingId} onNotice={setNotice} onError={setError} onReload={reload} onRevoke={setRevokeTarget} />)}
        </div>}
      </section>
    </>}

    <section className="members-role-note">
      <h2>Roles in your workspace</h2>
      <div><article><strong>Administrator</strong><p>Can manage the workspace, members, invitations, permissions, and planning modules.</p></article><article><strong>Planner / Manager</strong><p>Can help organise the wedding according to the module permissions assigned by an Administrator.</p></article></div>
    </section>

    {inviteOpen && <InviteDialog weddingId={weddingId} onClose={() => setInviteOpen(false)} onCreated={async (email) => { setInviteOpen(false); setNotice(`Invitation sent to ${email}.`); await reload() }} />}
    {revokeTarget && <ConfirmDialog title="Revoke invitation?" detail={`The invitation link for ${revokeTarget.email} will stop working immediately.`} confirmLabel="Revoke invitation" onCancel={() => setRevokeTarget(undefined)} onConfirm={() => void revokeInvitation()} />}
    {removeTarget && <ConfirmDialog title="Remove member?" detail="This person will lose access to the wedding workspace. You can invite them again later if needed." confirmLabel="Remove member" onCancel={() => setRemoveTarget(undefined)} onConfirm={() => void removeMember()} />}
    {permissionTarget && <PermissionsDialog weddingId={weddingId} member={permissionTarget} onClose={() => setPermissionTarget(undefined)} onSaved={async () => { setPermissionTarget(undefined); setNotice('Manager permissions updated.'); await reload() }} />}
  </section>
}

function InvitationRow({ invitation, weddingId, onNotice, onError, onReload, onRevoke }: { invitation: Invitation; weddingId: string; onNotice: (value: string) => void; onError: (value: string) => void; onReload: () => Promise<void>; onRevoke: (value: Invitation) => void }) {
  const [resending, setResending] = useState(false)
  const canResend = invitation.status === 'PENDING' || invitation.status === 'EXPIRED'

  async function resend() {
    setResending(true)
    onError('')
    try {
      await invitationApi.resendInvitation(weddingId, invitation.id, crypto.randomUUID())
      onNotice(`A new invitation email was sent to ${invitation.email}.`)
      await onReload()
    } catch (cause) {
      onError(messageFor(cause))
    } finally {
      setResending(false)
    }
  }

  return <article className="invitation-row">
    <div><strong>{invitation.email}</strong><small>{roleLabel(invitation.intended_role)} · Created {displayDate(invitation.created_at)}</small></div>
    <span className={`invitation-status invitation-status-${invitation.status.toLowerCase()}`}>{invitation.status.toLowerCase()}</span>
    <small className="invitation-expiry">{invitation.status === 'PENDING' ? `Expires ${displayDate(invitation.expires_at)}` : invitation.accepted_at ? `Accepted ${displayDate(invitation.accepted_at)}` : `Expires ${displayDate(invitation.expires_at)}`}</small>
    {canResend && <button className="members-text-action" disabled={resending} onClick={() => void resend()}>{resending ? 'Sending…' : 'Resend'}</button>}
    {invitation.status === 'PENDING' && <button className="members-danger-action" onClick={() => onRevoke(invitation)}>Revoke</button>}
  </article>
}

function InviteDialog({ weddingId, onClose, onCreated }: { weddingId: string; onClose: () => void; onCreated: (email: string) => Promise<void> }) {
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<InvitationRole>('MANAGER')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalizedEmail = email.trim().toLowerCase()
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
      setError('Enter a valid email address.')
      return
    }
    setSaving(true)
    setError('')
    try {
      await invitationApi.createInvitation(weddingId, normalizedEmail, role, crypto.randomUUID())
      await onCreated(normalizedEmail)
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      setSaving(false)
    }
  }

  return <Dialog title="Invite an organiser" onClose={onClose}>
    <p className="dialog-copy">Bring the people you trust into your shared wedding workspace.</p>
    <form className="invite-form" onSubmit={submit} noValidate>
      <label>Email address<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="planner@example.com" autoComplete="email" disabled={saving} /></label>
      <fieldset><legend>Workspace role</legend><label className={`role-choice ${role === 'MANAGER' ? 'is-selected' : ''}`}><input type="radio" checked={role === 'MANAGER'} onChange={() => setRole('MANAGER')} /><span><strong>Planner / Manager</strong><small>Help organise the wedding according to assigned planning permissions.</small></span></label><label className={`role-choice ${role === 'ADMIN' ? 'is-selected' : ''}`}><input type="radio" checked={role === 'ADMIN'} onChange={() => setRole('ADMIN')} /><span><strong>Administrator</strong><small>Manage the workspace, planning modules, members, and invitations.</small></span></label></fieldset>
      {error && <p className="members-error" role="alert">{error}</p>}
      <footer><button type="button" onClick={onClose} disabled={saving}>Cancel</button><button className="members-primary" type="submit" disabled={saving}>{saving ? 'Sending…' : 'Send invitation'}</button></footer>
    </form>
  </Dialog>
}

function PermissionsDialog({ weddingId, member, onClose, onSaved }: { weddingId: string; member: WeddingMember; onClose: () => void; onSaved: () => Promise<void> }) {
  const [permissions, setPermissions] = useState<Record<string, PermissionLevel>>()
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let active = true
    void invitationApi.memberPermissions(weddingId, member.id).then((result) => {
      if (active) setPermissions(result.data.stored_permissions)
    }).catch((cause) => {
      if (active) setError(messageFor(cause))
    })
    return () => { active = false }
  }, [weddingId, member.id])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!permissions) return
    setSaving(true)
    setError('')
    try {
      await invitationApi.replaceMemberPermissions(weddingId, member.id, permissions)
      await onSaved()
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      setSaving(false)
    }
  }

  return <Dialog title="Manager permissions" onClose={onClose}>
    <p className="dialog-copy">Choose what this Manager can access in the wedding workspace.</p>
    {!permissions && !error && <p className="members-empty">Loading permissions…</p>}
    {permissions && <form className="permissions-form" onSubmit={save}>{modules.map(([value, label]) => <label key={value}><span>{label}</span><select value={permissions[value] || 'NO_ACCESS'} onChange={(event) => setPermissions({ ...permissions, [value]: event.target.value as PermissionLevel })}><option value="NO_ACCESS">No access</option><option value="VIEW">View</option><option value="MANAGE">Manage</option></select></label>)}{error && <p className="members-error" role="alert">{error}</p>}<footer><button type="button" onClick={onClose} disabled={saving}>Cancel</button><button className="members-primary" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save permissions'}</button></footer></form>}
  </Dialog>
}

function ConfirmDialog({ title, detail, confirmLabel, onCancel, onConfirm }: { title: string; detail: string; confirmLabel: string; onCancel: () => void; onConfirm: () => void }) {
  return <Dialog title={title} onClose={onCancel}><p className="dialog-copy">{detail}</p><footer className="dialog-footer"><button onClick={onCancel}>Cancel</button><button className="members-danger" onClick={onConfirm}>{confirmLabel}</button></footer></Dialog>
}

function Dialog({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  return <div className="workspace-dialog-backdrop" role="presentation"><section className="workspace-dialog members-dialog" role="dialog" aria-modal="true" aria-label={title}><header><div><p>WEDDING WORKSPACE</p><h2>{title}</h2></div><button type="button" aria-label="Close" onClick={onClose}>×</button></header>{children}</section></div>
}
