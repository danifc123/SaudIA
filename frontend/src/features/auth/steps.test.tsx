import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { CredentialsStep } from './credentials-step'
import { EnrollStep } from './enroll-step'
import { PasswordStep } from './password-step'
import { RecoveryCodesPanel } from './recovery-codes-panel'
import { VerifyStep } from './verify-step'

afterEach(() => {
  vi.unstubAllGlobals()
})

function digitar(rotulo: string | RegExp, valor: string) {
  fireEvent.change(screen.getByLabelText(rotulo), { target: { value: valor } })
}

describe('Etapa de credenciais', () => {
  it('deveria_enviar_email_e_senha_quando_o_formulario_e_preenchido', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<CredentialsStep error={null} onSubmit={aoEnviar} pending={false} />)
    digitar(/^E-mail/, 'pessoa@example.com')
    digitar(/^Senha/, 'SenhaFicticia123')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    // Assert
    expect(aoEnviar).toHaveBeenCalledWith('pessoa@example.com', 'SenhaFicticia123')
  })

  it('deveria_marcar_os_campos_com_autocomplete_correto_para_o_gerenciador_de_senhas', () => {
    // Arrange / Act
    render(<CredentialsStep error={null} onSubmit={vi.fn()} pending={false} />)

    // Assert
    expect(screen.getByLabelText(/^E-mail/)).toHaveAttribute('autocomplete', 'username')
    expect(screen.getByLabelText(/^Senha/)).toHaveAttribute('autocomplete', 'current-password')
    expect(screen.getByLabelText(/^Senha/)).toHaveAttribute('type', 'password')
  })

  it('deveria_mostrar_a_mensagem_generica_sem_distinguir_email_de_senha_quando_ha_erro', () => {
    // Arrange / Act
    render(<CredentialsStep error="Credenciais inválidas" onSubmit={vi.fn()} pending={false} />)

    // Assert
    expect(screen.getByRole('alert')).toHaveTextContent('Credenciais inválidas')
  })

  it('deveria_nao_enviar_quando_algum_campo_esta_vazio', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<CredentialsStep error={null} onSubmit={aoEnviar} pending={false} />)
    digitar(/^E-mail/, 'pessoa@example.com')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    // Assert
    expect(aoEnviar).not.toHaveBeenCalled()
  })

  it('deveria_bloquear_o_botao_quando_o_envio_esta_em_andamento', () => {
    // Arrange / Act
    render(<CredentialsStep error={null} onSubmit={vi.fn()} pending />)

    // Assert
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeDisabled()
  })
})

describe('Etapa de troca de senha', () => {
  it('deveria_enviar_a_nova_senha_quando_a_confirmacao_e_igual', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<PasswordStep error={null} onSubmit={aoEnviar} pending={false} />)
    digitar(/^Nova senha/, 'NovaSenhaFicticia456')
    digitar(/^Confirmar nova senha/, 'NovaSenhaFicticia456')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar nova senha' }))

    // Assert
    expect(aoEnviar).toHaveBeenCalledWith('NovaSenhaFicticia456')
  })

  it('deveria_bloquear_o_envio_e_indicar_o_erro_na_confirmacao_quando_as_senhas_sao_diferentes', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<PasswordStep error={null} onSubmit={aoEnviar} pending={false} />)
    digitar(/^Nova senha/, 'NovaSenhaFicticia456')
    digitar(/^Confirmar nova senha/, 'OutraSenhaFicticia789')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar nova senha' }))

    // Assert
    expect(aoEnviar).not.toHaveBeenCalled()
    expect(screen.getByLabelText(/^Confirmar nova senha/)).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByText('As senhas não conferem.')).toBeInTheDocument()
  })

  it('deveria_mostrar_o_motivo_recebido_do_backend_e_marcar_os_campos_como_nova_senha', () => {
    // Arrange / Act
    render(<PasswordStep error="A senha deve ter 12 caracteres" onSubmit={vi.fn()} pending={false} />)

    // Assert
    expect(screen.getByRole('alert')).toHaveTextContent('A senha deve ter 12 caracteres')
    expect(screen.getByLabelText(/^Nova senha/)).toHaveAttribute('autocomplete', 'new-password')
    expect(screen.getByLabelText(/^Confirmar nova senha/)).toHaveAttribute('autocomplete', 'new-password')
  })
})

describe('Etapa de cadastro do 2FA', () => {
  const cadastro = { secret: 'SEGREDOFICTICIO', otpauthUri: 'otpauth://totp/Exemplo?secret=SEGREDOFICTICIO' }

  it('deveria_mostrar_o_qr_code_e_o_segredo_em_texto_quando_o_cadastro_foi_iniciado', () => {
    // Arrange / Act
    render(<EnrollStep enrollment={cadastro} error={null} onSubmit={vi.fn()} pending={false} />)

    // Assert
    expect(screen.getByRole('img', { name: /QR Code/ })).toBeInTheDocument()
    expect(screen.getByText('SEGREDOFICTICIO')).toBeInTheDocument()
  })

  it('deveria_enviar_o_codigo_de_6_digitos_quando_o_usuario_confirma', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<EnrollStep enrollment={cadastro} error={null} onSubmit={aoEnviar} pending={false} />)
    digitar(/^Código do aplicativo/, '123456')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))

    // Assert
    expect(aoEnviar).toHaveBeenCalledWith('123456')
  })

  it('deveria_nao_enviar_quando_o_codigo_esta_incompleto', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<EnrollStep enrollment={cadastro} error={null} onSubmit={aoEnviar} pending={false} />)
    digitar(/^Código do aplicativo/, '123')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))

    // Assert
    expect(aoEnviar).not.toHaveBeenCalled()
  })

  it('deveria_mostrar_codigo_invalido_quando_o_backend_recusa', () => {
    // Arrange / Act
    render(<EnrollStep enrollment={cadastro} error="Código inválido" onSubmit={vi.fn()} pending={false} />)

    // Assert
    expect(screen.getByRole('alert')).toHaveTextContent('Código inválido')
  })
})

describe('Painel dos códigos de recuperação', () => {
  const codigos = ['AAAA-1111', 'BBBB-2222']

  it('deveria_listar_os_codigos_e_manter_continuar_desabilitado_ate_confirmar_que_guardou', () => {
    // Arrange / Act
    render(<RecoveryCodesPanel codes={codigos} onContinue={vi.fn()} />)

    // Assert
    expect(screen.getByText('AAAA-1111')).toBeInTheDocument()
    expect(screen.getByText('BBBB-2222')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continuar' })).toBeDisabled()
  })

  it('deveria_habilitar_continuar_e_seguir_adiante_quando_o_usuario_marca_que_guardou', () => {
    // Arrange
    const aoContinuar = vi.fn()
    render(<RecoveryCodesPanel codes={codigos} onContinue={aoContinuar} />)

    // Act
    fireEvent.click(screen.getByLabelText('Guardei os códigos'))
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))

    // Assert
    expect(aoContinuar).toHaveBeenCalledTimes(1)
  })

  it('deveria_copiar_os_codigos_para_a_area_de_transferencia_quando_o_usuario_pede', () => {
    // Arrange
    const escrever = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { ...navigator, clipboard: { writeText: escrever } })
    render(<RecoveryCodesPanel codes={codigos} onContinue={vi.fn()} />)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Copiar códigos' }))

    // Assert
    expect(escrever).toHaveBeenCalledWith('AAAA-1111\nBBBB-2222')
  })
})

describe('Etapa de verificação do 2FA', () => {
  it('deveria_enviar_o_codigo_do_aplicativo_quando_o_usuario_verifica', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<VerifyStep error={null} onRestart={vi.fn()} onSubmit={aoEnviar} pending={false} />)
    digitar(/^Código do aplicativo/, '654321')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

    // Assert
    expect(aoEnviar).toHaveBeenCalledWith('654321')
  })

  it('deveria_enviar_o_codigo_de_recuperacao_quando_o_usuario_escolhe_essa_alternativa', () => {
    // Arrange
    const aoEnviar = vi.fn()
    render(<VerifyStep error={null} onRestart={vi.fn()} onSubmit={aoEnviar} pending={false} />)
    fireEvent.click(screen.getByRole('button', { name: 'Usar um código de recuperação' }))
    digitar(/^Código de recuperação/, 'AAAA-1111')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

    // Assert
    expect(aoEnviar).toHaveBeenCalledWith('AAAA-1111')
  })

  it('deveria_voltar_ao_login_quando_o_usuario_pede', () => {
    // Arrange
    const aoReiniciar = vi.fn()
    const aoEnviar = vi.fn()
    render(<VerifyStep error={null} onRestart={aoReiniciar} onSubmit={aoEnviar} pending={false} />)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Voltar ao login' }))

    // Assert
    expect(aoReiniciar).toHaveBeenCalledTimes(1)
    expect(aoEnviar).not.toHaveBeenCalled()
  })

  it('deveria_mostrar_o_erro_recebido_quando_o_codigo_e_recusado_ou_o_acesso_bloqueado', () => {
    // Arrange / Act
    render(<VerifyStep error="Código inválido" onRestart={vi.fn()} onSubmit={vi.fn()} pending={false} />)

    // Assert
    expect(screen.getByRole('alert')).toHaveTextContent('Código inválido')
  })
})
