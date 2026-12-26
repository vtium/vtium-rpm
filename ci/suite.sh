# shellcheck shell=bash
# Sourced by the scripts that read ci/suite.tsv, the one list of what the
# packages are built from.
#
# Each row names one program: its upstream version, the package revision, the
# commit that the source comes from, that commit's time in seconds since 1970,
# and the SHA-256 of the release's SHA256SUMS. SHA256SUMS holds the checksum
# of each file, so the row pins them all. ci/bump-release writes a released
# program's row. ci/make-trial writes the row of a trial, whose version ends
# with a plus sign and the start of its commit.
#
# SUITE names another list, for the tests and for a release that has yet to
# pass its checks.
# shellcheck disable=SC2034
programs=(vtium vtium-config vtium-tools)

# read_suite PROGRAM sets upstream, revision, commit, epoch and sums from
# PROGRAM's row, version to the RPM version, trial to yes or no, and files to
# the names of the three files that the build reads.
# shellcheck disable=SC2034 # the caller reads what this sets
read_suite() {
    local list=${SUITE:-$(dirname "${BASH_SOURCE[0]}")/suite.tsv} rows
    mapfile -t rows < <(awk -F '\t' -v n="$1" '$1 == n' "$list")
    if [[ ${#rows[@]} != 1 ]]; then
        echo "$list has ${#rows[@]} rows for '$1', and needs one" >&2
        return 1
    fi
    IFS=$'\t' read -r _ upstream revision commit epoch sums <<<"${rows[0]}"
    if ! [[ $upstream =~ ^[0-9]+(\.[0-9]+)*(-[a-z][a-z0-9.]*)?(\+[0-9a-f]{12})?$ && $revision =~ ^[1-9][0-9]*$ &&
        $commit =~ ^[0-9a-f]{40}$ && $epoch =~ ^[0-9]+$ && $sums =~ ^[0-9a-f]{64}$ ]]; then
        echo "The row for $1 in $list is not complete" >&2
        return 1
    fi
    trial=no
    if [[ $upstream == *+* ]]; then
        trial=yes
        if [[ ${upstream#*+} != "${commit:0:12}" ]]; then
            echo "The version of $1 in $list names another commit than its row" >&2
            return 1
        fi
    fi
    # RPM sorts a tilde before the end of the version, so 0.1.0~alpha.19
    # comes before 0.1.0. A plus sign sorts after it, so a trial meets a
    # package that asks for the version it stands in for.
    version=${upstream/-/\~}
    files=("$1-$upstream.tar.gz" "$1-$upstream-vendor.tar.zst" "$1-$upstream-dependencies.tsv")
}

# write_suite PROGRAM UPSTREAM REVISION COMMIT EPOCH SUMS puts the row in
# place of PROGRAM's.
write_suite() {
    local list=${SUITE:-$(dirname "${BASH_SOURCE[0]}")/suite.tsv} row new
    row=$(IFS=$'\t'; echo "$*")
    new=$(awk -F '\t' -v n="$1" -v row="$row" '$1 == n { print row; found = 1; next } { print }
        END { if (!found) print row }' "$list") || return 1
    printf '%s\n' "$new" >"$list"
}

# rpm_names PROGRAM VERSION RELEASE sets rpms to the files that PROGRAM's spec
# makes. RELEASE is the revision and the distribution, as in 1.fc44.
# shellcheck disable=SC2034 # the caller reads rpms
rpm_names() {
    local v=$2-$3
    case $1 in
        vtium) rpms=("vtium-$v.x86_64.rpm" "vtium-terminfo-$v.noarch.rpm") ;;
        vtium-config) rpms=("vtium-config-$v.x86_64.rpm") ;;
        vtium-tools) rpms=("vtium-tools-$v.x86_64.rpm" "vtium-tools-vt-$v.noarch.rpm") ;;
        *) return 1 ;;
    esac
}

# download URL FILE
download() {
    curl -fsSL --retry 3 --connect-timeout 30 --speed-limit 50000 --speed-time 20 --proto '=https' "$1" -o "$2"
}

# download_release PROGRAM UPSTREAM DIRECTORY puts the release's tag into
# DIRECTORY/tag.git and its files beside it. It checks nothing. ci/verify does.
download_release() {
    local tag=v$2 base=https://github.com/vtium/$1 file
    git clone --quiet --bare --depth 1 --branch "$tag" "$base.git" "$3/tag.git" || return 1
    for file in SHA256SUMS "$1-$2.tar.gz" "$1-$2-vendor.tar.zst" "$1-$2-dependencies.tsv"; do
        download "$base/releases/download/$tag/$file" "$3/$file" || return 1
    done
}

# read_target PROGRAM fedora|tumbleweed reads PROGRAM's row and sets what a
# release of its packages for one distribution is called: tag, native (the
# files as rpmbuild names them) and assets (the same files on GitHub, which
# takes no tilde in a name).
# shellcheck disable=SC2034 # the caller reads what this sets
read_target() {
    local target suffix
    case $2 in
        fedora) target=fedora-44-x86_64 suffix=fc44 ;;
        tumbleweed) target=tumbleweed-x86_64 suffix=tw ;;
        *) return 1 ;;
    esac
    read_suite "$1" && rpm_names "$1" "$version" "$revision.$suffix" || return 1
    native=("${rpms[@]}")
    assets=("${rpms[@]//\~/-}")
    [[ $1 == vtium ]] || target+=-$1
    tag=$target-v$upstream-$revision
}

# ask_spec PROGRAM fedora|tumbleweed|here ARGUMENT... passes the arguments to
# rpmspec, with PROGRAM's spec as the distribution reads it. "here" stands for
# the distribution that this runs on, with its own macros.
ask_spec() {
    local program=$1 defines=()
    case $2 in
        fedora) defines=(--define 'dist .fc44') ;;
        tumbleweed) defines=(--define 'suse_version 1699') ;;
        here) ;;
        *) return 1 ;;
    esac
    shift 2
    read_suite "$program" || return 1
    rpmspec "$@" "${defines[@]}" --define "upstream $upstream" --define "package_version $version" \
        --define "revision $revision" "$(dirname "${BASH_SOURCE[0]}")/../$program.spec"
}
