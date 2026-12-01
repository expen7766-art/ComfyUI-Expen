class ExpenWorkflowTools:
    """UI-only node: "Clear Previews" and "Revert to Saved" buttons.
    All logic lives in web/workflow_tools.js; this node never executes."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {}}

    RETURN_TYPES = ()
    FUNCTION = "run"
    CATEGORY = "Expen"

    def run(self):
        return ()


NODE_CLASS_MAPPINGS = {"Expen_WorkflowTools": ExpenWorkflowTools}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_WorkflowTools": "Workflow Tools"}
