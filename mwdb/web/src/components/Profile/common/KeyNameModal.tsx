import { useState, useRef } from "react";
import { ConfirmationModal } from "@mwdb-web/commons/ui";

type Props = {
    isOpen: boolean;
    onConfirm: (key: string, managementEnabled: boolean) => void;
    onClose: () => void;
    showManagementSwitch?: boolean;
};

export function KeyNameModal({
    isOpen,
    onConfirm,
    onClose,
    showManagementSwitch = false,
}: Props) {
    const [currentKeyName, setCurrentKeyName] = useState<string>("");
    const [managementEnabled, setManagementEnabled] = useState<boolean>(false);
    const ref = useRef<HTMLInputElement>(null);

    function handleClose() {
        onClose();
        setCurrentKeyName("");
        setManagementEnabled(false);
    }

    function handleConfirm() {
        onConfirm(currentKeyName, managementEnabled);
        setCurrentKeyName("");
        setManagementEnabled(false);
    }

    return (
        <ConfirmationModal
            isOpen={isOpen}
            onRequestClose={handleClose}
            buttonStyle="btn-primary"
            onConfirm={handleConfirm}
            onAfterOpen={() => ref.current?.focus()}
            message={`Name the API key`}
            confirmText="Create"
        >
            <form
                onSubmit={(e) => {
                    e.preventDefault();
                    handleConfirm();
                }}
            >
                <input
                    ref={ref}
                    className="form-control"
                    type="text"
                    placeholder="API key name..."
                    onChange={(e) => setCurrentKeyName(e.target.value)}
                    value={currentKeyName}
                />
                {showManagementSwitch && (
                    <div
                        className="form-check"
                        style={{ marginTop: "8px", textAlign: "left" }}
                    >
                        <input
                            className="form-check-input"
                            type="checkbox"
                            id="api-key-management-switch"
                            checked={managementEnabled}
                            onChange={(e) => setManagementEnabled(e.target.checked)}
                        />
                        <label
                            className="form-check-label"
                            htmlFor="api-key-management-switch"
                        >
                            Management API key
                        </label>
                        <div style={{ fontSize: "smaller" }}>
                            Allows this key to call user, group and API key
                            management endpoints. Available for your own
                            account (<code>manage_profile</code> capability)
                            or for other users with the{" "}
                            <code>manage_users</code> capability.
                        </div>
                    </div>
                )}
            </form>
        </ConfirmationModal>
    );
}
