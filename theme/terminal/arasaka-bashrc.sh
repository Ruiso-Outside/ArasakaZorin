# ============================================================
#  LAGO // bash: prompt e boas-vindas
#  Carregado pelo ~/.bashrc (linha adicionada pelo install.sh).
#  Para desligar as boas-vindas: export ARASAKA_BANNER=0 antes desta linha.
# ============================================================

case $- in *i*) ;; *) return ;; esac

__lago_a=$'\e[38;2;255;180;84m'    # luz
__lago_v=$'\e[38;2;255;143;122m'   # erro
__lago_p=$'\e[38;2;251;241;223m'   # papel
__lago_g=$'\e[38;2;150;177;177m'   # bruma
__lago_w=$'\e[38;2;160;104;66m'    # madeira
__lago_b=$'\e[1m'
__lago_n=$'\e[0m'

lago_banner() {
  local logo_file="/usr/share/arasaka/terminal/logo.txt"
  [ -r "$logo_file" ] || return 0
  local -a logo info
  mapfile -t logo < "$logo_file"

  local os kernel up mem host hora ola
  os=$(. /etc/os-release 2>/dev/null && printf '%s' "$PRETTY_NAME")
  kernel=$(uname -r)
  up=$(uptime -p 2>/dev/null | sed -E 's/^up //; s/weeks?/sem/; s/days?/d/; s/hours?/h/; s/minutes?/min/')
  mem=$(free -h 2>/dev/null | awk '/^(Mem|Mem.):/ {print $3 " de " $2; exit}')
  host=$(hostname 2>/dev/null || cat /etc/hostname)
  hora=$(date +%-H)
  if [ "$hora" -lt 5 ]; then ola="Boa madrugada"
  elif [ "$hora" -lt 12 ]; then ola="Bom dia"
  elif [ "$hora" -lt 18 ]; then ola="Boa tarde"
  else ola="Boa noite"; fi

  info=(
    ""
    ""
    ""
    "${__lago_a}${__lago_b}${ola}, ${USER}${__lago_n}"
    ""
    "${__lago_g}Computador   ${__lago_p}${host}"
    "${__lago_g}Sistema      ${__lago_p}${os}"
    "${__lago_g}Kernel       ${__lago_p}${kernel}"
    "${__lago_g}Ligado há    ${__lago_p}${up}"
    "${__lago_g}Memória      ${__lago_p}${mem}"
  )

  local cols=${COLUMNS:-$(tput cols 2>/dev/null || echo 80)}
  local i n=${#logo[@]} cor
  printf '\n'
  if [ "$cols" -ge 76 ]; then
    for ((i = 0; i < n; i++)); do
      cor=$__lago_a; [ "$i" -ge $((n - 2)) ] && cor=$__lago_w   # o barquinho é de madeira
      printf '  %s%s%s    %s%s\n' "$cor" "${logo[i]}" "$__lago_n" "${info[i]:-}" "$__lago_n"
    done
  else
    for ((i = 3; i < ${#info[@]}; i++)); do printf '  %s%s\n' "${info[i]}" "$__lago_n"; done
  fi
  printf '\n'
}

# versões "invisíveis" (\001..\002) para usar dentro de $(...) no prompt
__lago_pg=$'\001'"${__lago_g}"$'\002'
__lago_pa=$'\001'"${__lago_a}"$'\002'
__lago_pv=$'\001'"${__lago_v}"$'\002'

__lago_git() {
  local b
  b=$(git symbolic-ref --short HEAD 2>/dev/null || git rev-parse --short HEAD 2>/dev/null) || return 0
  printf ' %sem %s%s' "$__lago_pg" "$__lago_pa" "$b"
}

# o último comando falhou: mostra o código e a chama do prompt muda de cor
__lago_status() {
  local s=$?
  if [ "$s" -ne 0 ]; then __LAGO_ST=" ${__lago_pv}(saiu com ${s})"; __LAGO_C=$__lago_pv
  else __LAGO_ST=""; __LAGO_C=$__lago_pa; fi
}

case ";${PROMPT_COMMAND:-};" in
  *";__lago_status;"*) ;;
  *) PROMPT_COMMAND="__lago_status${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
esac

PS1='\[${__lago_g}\]╭ \[${__lago_p}\]\u\[${__lago_g}\]@\h \[${__lago_b}${__lago_p}\]\w\[${__lago_n}\]$(__lago_git)${__LAGO_ST}\n\[${__lago_g}\]╰ ${__LAGO_C}●\[${__lago_n}\] '

alias lago='lago_banner'
alias arasaka='lago_banner'   # nome antigo

if [ "${ARASAKA_BANNER:-1}" = "1" ] && [ -z "${ARASAKA_BANNER_SHOWN:-}" ]; then
  export ARASAKA_BANNER_SHOWN=1
  lago_banner
fi
