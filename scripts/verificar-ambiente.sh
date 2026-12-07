#!/usr/bin/env bash
# Diagnóstico somente de leitura. Rode no host, sem sudo.
set -u
printf '%s\n' 'Diagnóstico da fase 0 (somente leitura)'
for cmd in java mvn python3 blender ffmpeg podman docker virsh virt-install virt-manager qemu-system-x86_64; do
  if command -v "$cmd" >/dev/null 2>&1; then printf 'OK      %-22s %s\n' "$cmd" "$(command -v "$cmd")"; else printf 'AUSENTE %-22s\n' "$cmd"; fi
done
printf '\n%s\n' 'Java ativo:'
java -version 2>&1 | head -n 1 || true
printf '\n%s\n' 'Java 21 do projeto:'
project_java="${HOME}/.sdkman/candidates/java/21.0.12-tem/bin/java"
if [[ -x "$project_java" ]]; then "$project_java" -version 2>&1 | head -n 1; else printf '%s\n' 'Não encontrado no caminho previsto.'; fi
printf '\n%s\n' 'Dispositivos (disponibilidade não comprova funcionamento completo):'
for device in /dev/kvm /dev/dri/renderD128; do
  if [[ -e "$device" ]]; then ls -l "$device"; else printf 'AUSENTE %s\n' "$device"; fi
done
printf '\n%s\n' 'Espaço e memória:'
df -h .
free -h
printf '\n%s\n' 'Git:'
git status --short --branch
