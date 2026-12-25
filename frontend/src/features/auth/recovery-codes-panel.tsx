import { Alert, Button, Checkbox, FormActions, Stack, Text } from 'libpersonal-ui'
import { useState } from 'react'

interface RecoveryCodesPanelProps {
  codes: string[]
  onContinue: () => void
}

/** Exibe os códigos de recuperação uma única vez. "Continuar" só habilita depois de o usuário confirmar que os guardou. */
export function RecoveryCodesPanel({ codes, onContinue }: RecoveryCodesPanelProps) {
  const [saved, setSaved] = useState(false)
  const [copyNotice, setCopyNotice] = useState<string | null>(null)

  async function copy() {
    try {
      await navigator.clipboard.writeText(codes.join('\n'))
      setCopyNotice('Códigos copiados.')
    } catch {
      setCopyNotice('Não foi possível copiar. Anote os códigos manualmente.')
    }
  }

  return (
    <Stack gap={3}>
      <Alert tone="warning" title="Guarde estes códigos agora">
        Eles aparecem só desta vez. Cada um vale para um único acesso, caso você perca o aplicativo autenticador.
      </Alert>
      <ul aria-label="Códigos de recuperação">
        {codes.map((code) => (
          <li key={code}>
            <code>{code}</code>
          </li>
        ))}
      </ul>
      <Button onClick={copy} variant="ghost">
        Copiar códigos
      </Button>
      {copyNotice && <Text role="status" variant="small">{copyNotice}</Text>}
      <Checkbox checked={saved} label="Guardei os códigos" onChange={(e) => setSaved(e.target.checked)} />
      <FormActions>
        <Button block disabled={!saved} onClick={onContinue}>
          Continuar
        </Button>
      </FormActions>
    </Stack>
  )
}
