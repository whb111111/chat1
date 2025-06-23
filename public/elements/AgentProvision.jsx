import { useState } from 'react'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Button } from '@/components/ui/button'

export default function AgentProvision() {
    const [ txtName, setName ] = useState('');
    const [ txtUrl, setUrl ] = useState('');
    const [ txtDescription, setDescription ] = useState('');
    const [ isVisible, setVisible ] = useState(true)

    function handleName(e) {
        setName(e.target.value);
    }
    function handleUrl(e) {
        setUrl(e.target.value);
    }
    function handleDescription(e) {
        setDescription(e.target.value)
    }

    function get_agent_config() {
        setVisible(false)
        return {
            "name": txtName,
            "url": txtUrl,
            "description": txtDescription
        }
    }

    function handleConfirm() {
        callAction(Object.assign({name: "provide", payload: {"result": get_agent_config()}}))
    }

    return (
        <>
            <div id="custom-input">
                <Label>Name:</Label>
                <Input id="txtInput" value={txtName} onChange={handleName} />
                <Label>URL:</Label>
                <Input id="txtURL" value={txtUrl} onChange={handleUrl} />
                <label>Description:</label>
                <Input id="txtDescription" value={txtDescription} onChange={handleDescription} />
                <br />
                <Button className={isVisible ? "": "hidden"}  onClick={handleConfirm}>Confirm</Button>
            </div>
        </>
    )
}