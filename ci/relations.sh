# shellcheck shell=bash
# Sourced by ci/test-specs and ci/check-packages.
#
# written_relations PACKAGE fedora|tumbleweed VERSION-RELEASE lists each
# relation that the specs write for a package. A solver often reaches the same
# result without one of them, so only a written list shows that one is gone.
# Change this list together with the specs.
written_relations() {
    local first=0.1.0~alpha.19
    echo "provides: $1 = $3"
    case $1 in
        vtium)
            printf 'requires: %s\n' /bin/sh /usr/bin/login /usr/bin/systemd-sysusers 'libEGL.so.1()(64bit)' \
                'libgbm.so.1()(64bit)' findutils grep policycoreutils sed selinux-policy-targeted systemd \
                "vtium-terminfo = $3"
            printf 'recommends: %s\n' vtium-config vtium-tools
            echo "provides: vtium-console = $3"
            case $2 in
                fedora) printf 'requires: %s\n' systemd-pam libselinux-utils procps-ng ;;
                tumbleweed) printf 'requires: %s\n' selinux-tools procps ;;
                *) return 1 ;;
            esac
            ;;
        vtium-terminfo) echo 'requires: /bin/sh' ;;
        vtium-config)
            echo "requires: vtium >= $first"
            echo "conflicts: vtium < $first"
            ;;
        vtium-tools)
            echo 'recommends: vtium-tools-vt'
            echo "conflicts: vtium < $first"
            ;;
        vtium-tools-vt)
            echo "requires: vtium-tools = $3"
            echo 'conflicts: /usr/bin/vt'
            ;;
        *) return 1 ;;
    esac
}
# shellcheck disable=SC2034 # the scripts that source this read it
relation_fields=(requires recommends suggests supplements enhances conflicts obsoletes provides)
